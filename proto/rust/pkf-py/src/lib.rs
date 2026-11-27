//! Python binding for the Rust PKF codec (design M0: "Rust codec with Python binding").
//!
//!     import pkf_codec_rs as r
//!     r.canonical(b"---\ntype: note\nid: pk_1\n---\nBody\n") -> bytes
//!     r.content_hash(data) -> str      r.revision(slug, data) -> str      r.row_json(data) -> str
//! Every function raises ValueError("<error-code>: ...") for input outside the grammar.
use pkf_codec as codec;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;

fn err(e: codec::CodecError) -> PyErr {
    PyValueError::new_err(format!("{}: {}", e.kind.code(), e.detail))
}

#[pyfunction]
fn canonical<'py>(py: Python<'py>, data: &[u8]) -> PyResult<Bound<'py, PyBytes>> {
    let (h, b) = codec::parse(data).map_err(err)?;
    let c = codec::canonical(&h, &b).map_err(err)?;
    Ok(PyBytes::new(py, c.as_bytes()))
}

#[pyfunction]
fn content_hash(data: &[u8]) -> PyResult<String> {
    let (h, b) = codec::parse(data).map_err(err)?;
    codec::content_hash(&h, &b).map_err(err)
}

#[pyfunction]
fn revision(slug: &str, data: &[u8]) -> PyResult<String> {
    let (h, b) = codec::parse(data).map_err(err)?;
    codec::revision(slug, &h, &b).map_err(err)
}

#[pyfunction]
fn row_json(data: &[u8]) -> PyResult<String> {
    let (h, _) = codec::parse(data).map_err(err)?;
    Ok(codec::to_json(&h))
}

/// canonical text, content hash, revision and row JSON in one call (one parse).
#[pyfunction]
fn process<'py>(py: Python<'py>, data: &[u8], slug: &str) -> PyResult<(Bound<'py, PyBytes>, String, String, String)> {
    let (h, b) = codec::parse(data).map_err(err)?;
    let c = codec::canonical(&h, &b).map_err(err)?;
    let hash = codec::sha256_hex(c.as_bytes());
    let rev = codec::revision_from_hash(slug, &hash);
    Ok((PyBytes::new(py, c.as_bytes()), hash, rev, codec::to_json(&h)))
}

#[pymodule]
fn pkf_codec_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(canonical, m)?)?;
    m.add_function(wrap_pyfunction!(content_hash, m)?)?;
    m.add_function(wrap_pyfunction!(revision, m)?)?;
    m.add_function(wrap_pyfunction!(row_json, m)?)?;
    m.add_function(wrap_pyfunction!(process, m)?)?;
    Ok(())
}
