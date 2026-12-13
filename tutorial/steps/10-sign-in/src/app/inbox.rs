//! The game's maker's inbox: every note from every board, the newest first.

use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{error::redirect, href, page},
    view::{View, attributes, view},
};

use crate::{
    app::{sign_in, sign_out},
    components::{
        button::{ButtonVariant, button},
        card::{card, card_content},
    },
    db::db,
    features::notes,
};

#[page(with(Metadata::new().title("Inbox | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    if !sign_in::signed_in(cx).await? {
        return Err(redirect(href!(sign_in::page).resolve(cx)).into());
    }
    let notes = notes::newest(db(cx)).await?;
    Ok(view! {
        <div class="flex items-center justify-between">
            <h1>"Inbox"</h1>
            <form method="post" action=(href!(sign_out::sign_out))>
                button(
                    variant: ButtonVariant::Outline,
                    attrs: attributes! { type="submit" },
                    "Sign out"
                )
            </form>
        </div>
        <ul class="space-y-3">
            for note in notes {
                <li>
                    card(
                        card_content(
                            <p class="text-sm text-muted-foreground">
                                "Board "
                                (note.board)
                                if let Some(stars) = note.stars {
                                    " · "
                                    (stars)
                                    " of 5 stars"
                                }
                                " · Me too: "
                                (note.me_too)
                            </p>
                            <p>(note.body)</p>
                        )
                    )
                </li>
            }
        </ul>
    })
}
