//! Bounded event queue with back-pressure and pause. The producer (host/kernel side) never blocks.
use crate::manifest::Manifest;
use crate::runtime::*;
use std::collections::VecDeque;
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering};
use std::sync::{Arc, Condvar, Mutex};

#[derive(Debug, PartialEq, Clone, Copy)]
pub enum Push { Queued, Full, Paused }

pub struct Pump {
    q: Arc<(Mutex<VecDeque<Event>>, Condvar)>,
    cap: usize,
    pub overflows: AtomicU64,
    pause_after: u64,
    pub paused: Arc<AtomicBool>,
    pub needs_resync: AtomicBool,
    pub delivered: Arc<AtomicU64>,
    pub failed: Arc<AtomicU64>,
    pub max_len: Arc<AtomicUsize>,
    stop: Arc<AtomicBool>,
    th: Option<std::thread::JoinHandle<()>>,
}

impl Pump {
    pub fn start(rt: Arc<Runtime>, loaded: Arc<Loaded>, pause_after: u64) -> Pump {
        let m: Arc<Manifest> = loaded.manifest.clone();
        let q = Arc::new((Mutex::new(VecDeque::new()), Condvar::new()));
        let (delivered, failed, max_len) = (Arc::new(AtomicU64::new(0)), Arc::new(AtomicU64::new(0)), Arc::new(AtomicUsize::new(0)));
        let (stop, paused) = (Arc::new(AtomicBool::new(false)), Arc::new(AtomicBool::new(false)));
        let (q2, d2, f2, s2, p2) = (q.clone(), delivered.clone(), failed.clone(), stop.clone(), paused.clone());
        let th = std::thread::spawn(move || {
            let tr = tokio::runtime::Builder::new_current_thread().enable_time().build().unwrap();
            tr.block_on(async move {
                let mut sess = rt.session(&loaded).await.unwrap();
                loop {
                    let ev = {
                        let (lk, cv) = &*q2;
                        let mut g = lk.lock().unwrap();
                        loop {
                            if s2.load(Ordering::Relaxed) { return; }
                            if p2.load(Ordering::Relaxed) { g.clear(); }
                            if let Some(e) = g.pop_front() { break e; }
                            g = cv.wait_timeout(g, std::time::Duration::from_millis(20)).unwrap().0;
                        }
                    };
                    let o = sess.on_event(ev).await;
                    if o.failure.is_some() { f2.fetch_add(1, Ordering::Relaxed); p2.store(true, Ordering::Relaxed); }
                    d2.fetch_add(1, Ordering::Relaxed);
                }
            });
        });
        Pump { q, cap: m.budget.queue, overflows: AtomicU64::new(0), pause_after, paused, needs_resync: AtomicBool::new(false),
               delivered, failed, max_len, stop, th: Some(th) }
    }

    /// Never blocks.
    pub fn push(&self, ev: Event) -> Push {
        if self.paused.load(Ordering::Relaxed) { return Push::Paused; }
        let (lk, cv) = &*self.q;
        let mut g = lk.lock().unwrap();
        if g.len() >= self.cap {
            let n = self.overflows.fetch_add(1, Ordering::Relaxed) + 1;
            if n >= self.pause_after {
                self.paused.store(true, Ordering::Relaxed);
                self.needs_resync.store(true, Ordering::Relaxed);
                g.clear();
                return Push::Paused;
            }
            return Push::Full;
        }
        g.push_back(ev);
        self.max_len.fetch_max(g.len(), Ordering::Relaxed);
        cv.notify_one();
        Push::Queued
    }
    pub fn queue_len(&self) -> usize { self.q.0.lock().unwrap().len() }
}
impl Drop for Pump {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        self.q.1.notify_all();
        if let Some(t) = self.th.take() { let _ = t.join(); }
    }
}
