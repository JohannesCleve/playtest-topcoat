mod number;

use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{href, page},
    view::{View, view},
};

use crate::{
    components::card::{card, card_description, card_header, card_title},
    db::db,
    features::boards,
};

#[page(with(Metadata::new().title("Boards | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    let boards = boards::all(db(cx)).await?;
    Ok(view! {
        <h1>"Boards"</h1>
        <ul class="grid gap-4 sm:grid-cols-3">
            for board in &boards {
                <li>
                    card(
                        card_header(
                            card_title(
                                <a
                                    href=(href!(number::page, number: board.number))
                                    class="hover:text-primary"
                                >
                                    "Board "
                                    (board.number)
                                </a>
                            )
                            card_description((&board.tier))
                        )
                    )
                </li>
            }
        </ul>
    })
}
