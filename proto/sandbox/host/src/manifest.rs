use serde::Deserialize;

#[derive(Deserialize, Clone, Debug, Default, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum WriteMode {
    #[default]
    None,
    Propose,
    Apply,
}

#[derive(Deserialize, Clone, Debug, Default)]
pub struct Writes {
    #[serde(default)]
    pub mode: WriteMode,
    #[serde(default)]
    pub types: Vec<String>,
}

#[derive(Deserialize, Clone, Debug)]
pub struct SendGrant {
    pub provider: String,
    #[serde(default)]
    pub remote_ok: bool,
    /// Record types whose content may go to this provider. Empty = any readable type.
    #[serde(default)]
    pub types: Vec<String>,
}

#[derive(Deserialize, Clone, Debug)]
pub struct Budget {
    pub fuel_per_call: u64,
    pub wall_ms: u64,
    pub memory_mb: usize,
    #[serde(default = "d_queue")]
    pub queue: usize,
    /// Proposed addition: cap on host calls per guest call (counts every import, WASI included).
    #[serde(default)]
    pub host_calls_per_call: Option<u64>,
    /// Proposed addition: cap on wall time spent inside host imports per guest call.
    #[serde(default)]
    pub host_ms_per_call: Option<u64>,
    /// Proposed addition: host-cost units charged per host call (+ `host_fuel_per_us` per microsecond in host), capped by host_cost_per_call.
    #[serde(default)]
    pub host_cost_per_call: Option<u64>,
    #[serde(default)]
    pub host_call_fuel: u64,
    #[serde(default)]
    pub host_fuel_per_us: u64,
    /// Trap (instead of returning -1 to the guest) when memory.grow is refused.
    #[serde(default)]
    pub trap_on_grow_failure: bool,
    /// Largest accepted run-job result / write payload, bytes (post-lift check; see REPORT).
    #[serde(default = "d_result")]
    pub max_result_bytes: usize,
    /// Wrap the call in a tokio timeout of wall_ms + grace (the only thing that interrupts a blocked host call).
    #[serde(default = "d_true")]
    pub outer_timeout: bool,
}
fn d_queue() -> usize { 1000 }
fn d_result() -> usize { 16 << 20 }
fn d_true() -> bool { true }

#[derive(Deserialize, Clone, Debug)]
pub struct Manifest {
    pub name: String,
    #[serde(default)]
    pub reads: Vec<String>,
    #[serde(default)]
    pub writes: Writes,
    #[serde(default)]
    pub send: Vec<SendGrant>,
    /// Grants host `now()` AND real WASI clocks. Without it WASI clocks are virtual.
    #[serde(default)]
    pub clock: bool,
    pub budget: Budget,
}

impl Manifest {
    pub fn parse(s: &str) -> Result<Self, toml::de::Error> {
        toml::from_str(s)
    }
}
