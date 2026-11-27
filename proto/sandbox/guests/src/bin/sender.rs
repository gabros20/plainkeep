use sandbox_guests::*;
// input: provider=P,ids=rtype:id;rtype:id,read=rtype:id (read first => taint)
guest!(|_j, _k, input| {
    if let Some(r) = arg(&input, "read") { if let Some((t, i)) = r.split_once(':') { let _ = host::read(t, i); } }
    let ids: Vec<RecordRef> = arg(&input, "ids").unwrap_or_default().split(';').filter(|s| !s.is_empty())
        .filter_map(|s| s.split_once(':')).map(|(t, i)| RecordRef { rtype: t.into(), id: i.into() }).collect();
    let p = arg(&input, "provider").unwrap_or_default();
    Ok(format!("send={:?}", host::send(&p, b"payload", &ids)))
});
