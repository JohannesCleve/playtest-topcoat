//! The game's maker's inbox: every note from every board, the newest first,
//! with a status for each.

use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::{
        error::{bad_request, not_found, redirect, unauthorized},
        href, page,
    },
    runtime::{Event, procedure, signal},
    view::{View, attributes, component, view},
};

use crate::{
    app::{sign_in, sign_out},
    components::{
        button::{ButtonVariant, button},
        card::{card, card_content},
        toggle::{ToggleKind, ToggleSize, toggle, toggle_group},
    },
    db::db,
    features::notes::{self, Note, Status},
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
            #[key(note.id)]
            for note in notes {
                inbox_card(note: note)
            }
        </ul>
    })
}

/// One note in the inbox, with a toggle for each status.
#[component]
async fn inbox_card(cx: &Cx, note: Note) -> Result<impl View> {
    let id = note.id;
    let group = format!("status-{id}");
    let current = signal(cx, || note.status.name().to_owned());
    Ok(view! {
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
                    <p>(&note.body)</p>
                    toggle_group(
                        attrs: attributes! { class="mt-3" },
                        for status in Status::ALL {
                            let name = status.name();
                            toggle(
                                kind: ToggleKind::Exclusive,
                                size: ToggleSize::Sm,
                                attrs: attributes! {
                                    name=(&group)
                                    value=(name)
                                    :checked=$(current.get() == name)
                                    @change=$(async |_e: Event| {
                                        let saved = set_status(id, name.to_owned()).await;
                                        current.set(saved);
                                    })
                                },
                                (status.label())
                            )
                        }
                    )
                )
            )
        </li>
    })
}

/// Gives a note a new status, and returns the name of the status it has now.
/// Only the game's maker may.
#[procedure]
async fn set_status(cx: &Cx, id: i64, status: String) -> Result<String> {
    if !sign_in::signed_in(cx).await? {
        return Err(unauthorized().into());
    }
    let status: Status = status.parse().map_err(bad_request)?;
    if !notes::set_status(db(cx), id, status).await? {
        return Err(not_found().into());
    }
    Ok(status.name().to_owned())
}
