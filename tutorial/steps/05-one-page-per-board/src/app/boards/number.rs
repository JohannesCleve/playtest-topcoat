//! The page of one board, such as /boards/3 for board 3.

use topcoat::{
    Result,
    context::{Cx, memoize},
    metadata::Metadata,
    router::{error::RouterErrorExt, module_param, page},
    view::{View, view},
};

use crate::{
    db::db,
    features::boards::{self, Board},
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
    Ok(view! {
        <h1>
            "Board "
            (board.number)
        </h1>
        <p class="text-muted-foreground">
            "Tier "
            (&board.tier)
        </p>
        <p>"No notes yet."</p>
    })
}
