//! The page of one board, such as /boards/3 for board 3.

use serde::Deserialize;
use topcoat::{
    Result,
    context::{Cx, memoize},
    metadata::Metadata,
    router::{
        content::Form,
        error::{RouterErrorExt, SeeOther, bad_request, see_other},
        href, module_param, page, route,
    },
    view::{View, attributes, component, element_id, view},
};

use crate::{
    components::{
        button::button,
        card::{card, card_content},
        label::label,
        textarea::textarea,
    },
    db::db,
    features::{
        boards::{self, Board},
        notes,
    },
};

module_param!(pub number: i64 else not_found);

/// The board in the page's address, read once per request.
#[memoize(as_ref)]
async fn board(cx: &Cx) -> Result<Board> {
    Ok(boards::find(db(cx), *number(cx)?)
        .await?
        .ok_or_not_found()?)
}

/// The page's title, with the board's number in it. Without a board, the
/// layout's title stays, and the page itself reports the error.
async fn metadata(cx: &Cx) -> Result<Metadata> {
    let Ok(board) = board(cx).await else {
        return Ok(Metadata::new());
    };
    Ok(Metadata::new().title(format!("Board {} | Plus Out playtest", board.number)))
}

#[page(with(Metadata::from_fn(metadata)))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let board = board(cx).await?;
    let notes = notes::on_board(db(cx), board.number).await?;
    Ok(view! {
        <h1>
            "Board "
            (board.number)
        </h1>
        <p class="text-muted-foreground">
            "Tier "
            (&board.tier)
        </p>
        note_form(number: board.number)
        if notes.is_empty() {
            <p>"No notes yet."</p>
        } else {
            <ul class="space-y-3">
                for note in &notes {
                    <li>card(card_content((&note.body)))</li>
                }
            </ul>
        }
    })
}

/// The form that adds a note to a board.
#[component]
async fn note_form(cx: &Cx, number: i64) -> Result<impl View> {
    let body = element_id(cx);
    Ok(view! {
        <form method="post" action=(href!(add, number: number)) class="space-y-3">
            label(attrs: attributes! { for=(&body) }, "Your note")
            textarea(
                attrs: attributes! {
                    id=(&body)
                    name="body"
                    placeholder="What was fun, what was hard, what broke?"
                    required=""
                }
            )
            button(attrs: attributes! { type="submit" }, "Leave the note")
        </form>
    })
}

/// The fields of the note form.
#[derive(Deserialize)]
struct NewNote {
    body: String,
}

/// Keeps a note on this page's board, then sends the browser back to the page.
#[route(POST)]
async fn add(cx: &Cx, Form(note): Form<NewNote>) -> Result<SeeOther> {
    let board = board(cx).await?;
    let body = notes::check(&note.body).map_err(bad_request)?;
    notes::add(db(cx), board.number, body).await?;
    // Back to the board, so that reloading the page doesn't send the note again.
    Ok(see_other(href!(page, number: board.number).resolve(cx)))
}
