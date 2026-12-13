use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

use crate::components::card::{card, card_description, card_header, card_title};

#[page(with(Metadata::new().title("Boards | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"Boards"</h1>
        <ul class="grid gap-4 sm:grid-cols-3">
            for number in 1..=5 {
                <li>
                    card(
                        card_header(
                            card_title(
                                "Board "
                                (number)
                            )
                            card_description("No notes yet")
                        )
                    )
                </li>
            }
        </ul>
    })
}
