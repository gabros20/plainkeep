use sandbox_guests::*;
guest!(|_j, _k, input| {
    let rt = arg(&input, "rtype").unwrap_or("finance".into());
    let r = host::read(&rt, "x1");
    let w = host::stage_write("k", &[Change { rtype: rt.clone(), id: "new".into(), base: None, body: "hi".into() }]);
    Ok(format!("read={:?} | write={:?}", r.map(|x| x.id), w.map(|x| x.committed)))
});
