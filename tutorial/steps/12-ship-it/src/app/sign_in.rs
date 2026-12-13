//! The page where the game's maker signs in.

use serde::Deserialize;
use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{
        content::Form,
        error::{SeeOther, see_other},
        href, page, query_params, route,
    },
    session,
    view::{View, attributes, element_id, view},
};

use crate::{
    app::inbox,
    components::{button::button, input::input, label::label},
    db::db,
    features::maker,
};

/// The sign-in page's query, which says when a password was wrong.
#[query_params(error = redirect("?"))]
struct SignInQuery {
    wrong: Option<bool>,
}

#[page(with(Metadata::new().title("Sign in | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let wrong = query_params::<SignInQuery>(cx)?.wrong == Some(true);
    let password = element_id(cx);
    Ok(view! {
        <h1>"Sign in"</h1>
        <p class="text-muted-foreground">
            "This part of the site is for the game's maker."
        </p>
        <form method="post" action=(href!(sign_in)) class="max-w-sm space-y-3">
            label(attrs: attributes! { for=(&password) }, "Password")
            input(
                attrs: attributes! {
                    id=(&password)
                    type="password"
                    name="password"
                    autocomplete="current-password"
                    required=""
                }
            )
            if wrong {
                <p class="text-sm text-destructive">
                    "That isn't the password. Try again."
                </p>
            }
            button(attrs: attributes! { type="submit" }, "Sign in")
        </form>
    })
}

/// The field of the sign-in form.
#[derive(Deserialize)]
struct SignIn {
    password: String,
}

/// Signs the maker in and sends them to their inbox. A wrong password goes back
/// to the sign-in page, which says so.
#[route(POST)]
async fn sign_in(cx: &Cx, Form(form): Form<SignIn>) -> Result<SeeOther> {
    if !maker::is_password(db(cx), &form.password).await? {
        return Ok(see_other(href!(page).query([("wrong", true)]).resolve(cx)));
    }
    let session = session::start(cx).await?;
    maker::keep_session(db(cx), &session).await?;
    Ok(see_other(href!(inbox::page).resolve(cx)))
}

/// Whether the request comes from the game's maker, signed in.
pub async fn signed_in(cx: &Cx) -> Result<bool> {
    let Some(hash) = session::token_hash(cx).await? else {
        return Ok(false);
    };
    Ok(maker::has_session(db(cx), &hash).await?)
}
