use pkf_codec::{CodecError, Header};
use serde::{Deserialize, Serialize};
use std::fmt;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Store {
    Files,
    Table,
}
impl Store {
    pub fn as_str(&self) -> &'static str {
        match self {
            Store::Files => "files",
            Store::Table => "table",
        }
    }
    pub fn parse(s: &str) -> Store {
        if s == "table" { Store::Table } else { Store::Files }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Op {
    Put,
    Delete,
}

#[derive(Clone, Debug)]
pub struct Change {
    pub op: Op,
    pub id: String,
    pub slug: String,
    pub path: String,
    pub header: Option<Header>,
    pub body: Option<String>,
    pub base: Option<String>,
    pub store: Option<Store>,
}

/// The durable form of a change inside the intent log (same JSON shape as kernel.py's dump_changes).
#[derive(Serialize, Deserialize)]
pub struct IntentChange {
    pub op: Op,
    pub id: String,
    pub slug: String,
    pub path: String,
    pub header: Option<String>,
    pub body: Option<String>,
    pub base: Option<String>,
    pub store: Store,
}

impl Change {
    pub fn store(&self) -> Store {
        self.store.unwrap_or(Store::Files)
    }
    pub fn to_intent(&self) -> IntentChange {
        IntentChange {
            op: self.op,
            id: self.id.clone(),
            slug: self.slug.clone(),
            path: self.path.clone(),
            header: self.header.as_ref().map(pkf_codec::to_json),
            body: self.body.clone(),
            base: self.base.clone(),
            store: self.store(),
        }
    }
    pub fn from_intent(i: IntentChange) -> Result<Change, KError> {
        Ok(Change {
            op: i.op,
            id: i.id,
            slug: i.slug,
            path: i.path,
            header: match i.header {
                Some(h) => Some(pkf_codec::from_json(&h)?),
                None => None,
            },
            body: i.body,
            base: i.base,
            store: Some(i.store),
        })
    }
}

#[derive(Clone, Debug)]
pub struct Rec {
    pub store: Store,
    pub path: String,
    pub slug: String,
    pub header: Header,
    pub body: String,
    pub rev: String,
}

#[derive(Debug)]
pub enum KError {
    /// The request breaks a rule or is based on a stale revision. Nothing was written.
    Refused(String),
    Codec(CodecError),
    Io(std::io::Error),
    Sql(rusqlite::Error),
    Json(serde_json::Error),
}
impl fmt::Display for KError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            KError::Refused(s) => write!(f, "refused: {s}"),
            KError::Codec(e) => write!(f, "codec: {e}"),
            KError::Io(e) => write!(f, "io: {e}"),
            KError::Sql(e) => write!(f, "sql: {e}"),
            KError::Json(e) => write!(f, "json: {e}"),
        }
    }
}
impl std::error::Error for KError {}
impl From<CodecError> for KError {
    fn from(e: CodecError) -> Self {
        KError::Codec(e)
    }
}
impl From<std::io::Error> for KError {
    fn from(e: std::io::Error) -> Self {
        KError::Io(e)
    }
}
impl From<rusqlite::Error> for KError {
    fn from(e: rusqlite::Error) -> Self {
        KError::Sql(e)
    }
}
impl From<serde_json::Error> for KError {
    fn from(e: serde_json::Error) -> Self {
        KError::Json(e)
    }
}
pub type KResult<T> = Result<T, KError>;

pub fn slug_of(path: &str) -> String {
    let name = path.rsplit('/').next().unwrap_or(path);
    name.strip_suffix(".md").unwrap_or(name).to_lowercase()
}
