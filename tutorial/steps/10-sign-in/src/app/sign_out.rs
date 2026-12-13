//! Where the game's maker signs out.

use topcoat::{
    Result,
    context::Cx,
    router::{
        error::{SeeOther, see_other},
        href, route,
    },
    session,
};

use crate::{db::db, features::maker};

/// Ends the maker's session, and sends them to the home page.
#[route(POST)]
pub async fn sign_out(cx: &Cx) -> Result<SeeOther> {
    if let Some(hash) = session::stop(cx).await? {
        maker::end_session(db(cx), &hash).await?;
    }
    Ok(see_other(href!(super::home).resolve(cx)))
}
