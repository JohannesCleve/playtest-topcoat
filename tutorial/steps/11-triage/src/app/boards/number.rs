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
    runtime::{Event, procedure, shard, signal},
    view::{View, attributes, component, element_id, view},
};

use crate::{
    components::{
        badge::{BadgeVariant, badge},
        button::{ButtonSize, ButtonVariant, button},
        card::{card, card_content},
        input::input,
        label::label,
        textarea::textarea,
        toggle::{ToggleKind, ToggleSize, toggle, toggle_group},
    },
    db::db,
    features::{
        boards::{self, Board},
        notes::{self, MAX_LEN, MAX_STARS, Note, Order, Status},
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
    let order = signal(cx, || "newest".to_owned());
    let word = signal(cx, String::new);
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
        <div class="flex flex-wrap items-center gap-3">
            toggle_group(
                for (name, words) in ORDERS {
                    toggle(
                        kind: ToggleKind::Exclusive,
                        size: ToggleSize::Sm,
                        attrs: attributes! {
                            name="order"
                            value=(name)
                            :checked=$(order.get() == name)
                            @change=$(|_e: Event| order.set(name.to_owned()))
                        },
                        (words)
                    )
                }
            )
            <div class="min-w-48 flex-1">
                input(
                    attrs: attributes! {
                        type="search"
                        placeholder="Find a word"
                        aria-label="Find a word"
                        @input=$(|e: Event| word.set(e.target.value))
                    }
                )
            </div>
        </div>
        note_list(board: board.number, order: $(order.get()), word: $(word.get()))
    })
}

/// The orders a player can pick, by the name the page sends and the words it shows.
const ORDERS: [(&str, &str); 3] = [
    ("newest", "Newest"),
    ("agreed", "Most agreed"),
    ("fewest", "Fewest stars"),
];

/// The notes on a board, in the order the player picked and with the word they
/// typed. The server renders the list again whenever either changes.
#[shard]
async fn note_list(cx: &Cx, board: i64, order: String, word: String) -> Result<impl View> {
    let order: Order = order.parse().map_err(bad_request)?;
    let notes = notes::on_board(db(cx), board, order, word.trim()).await?;
    let none = if word.trim().is_empty() {
        "No notes yet."
    } else {
        "No notes have that word."
    };
    Ok(view! {
        if notes.is_empty() {
            <p>(none)</p>
        } else {
            <ul class="space-y-3">
                #[key(note.id)]
                for note in notes {
                    note_card(note: note)
                }
            </ul>
        }
    })
}

/// One note, with its stars and a button for players who agree.
#[component]
async fn note_card(cx: &Cx, note: Note) -> Result<impl View> {
    let id = note.id;
    let count = signal(cx, || note.me_too);
    Ok(view! {
        <li id=(element_id(cx))>
            card(
                card_content(
                    if note.status != Status::Open {
                        badge(
                            variant: BadgeVariant::Secondary,
                            attrs: attributes! { class="mb-2" },
                            (note.status.label())
                        )
                    }
                    if let Some(stars) = note.stars {
                        <p
                            class="text-primary"
                            role="img"
                            aria-label=(format!("{stars} of 5 stars"))
                        >
                            for n in 1..=MAX_STARS {
                                if n <= stars {
                                    "★"
                                } else {
                                    "☆"
                                }
                            }
                        </p>
                    }
                    <p>(&note.body)</p>
                    button(
                        variant: ButtonVariant::Outline,
                        size: ButtonSize::Sm,
                        attrs: attributes! {
                            type="button"
                            class="mt-3"
                            @click=$(async |_e: Event| {
                                let total = me_too(id).await;
                                count.set(total);
                            })
                        },
                        "Me too: "
                        $(count.get())
                    )
                )
            )
        </li>
    })
}

/// Counts one more player who agrees with a note, and returns how many agree now.
#[procedure]
async fn me_too(cx: &Cx, id: i64) -> Result<i64> {
    Ok(notes::agree(db(cx), id).await?.ok_or_not_found()?)
}

/// The form that adds a note to a board.
#[component]
async fn note_form(cx: &Cx, number: i64) -> Result<impl View> {
    let body = element_id(cx);
    let text = signal(cx, String::new);
    let stars = signal(cx, || 0_i64);
    Ok(view! {
        <form method="post" action=(href!(add, number: number)) class="space-y-3">
            <fieldset class="space-y-2">
                <legend class="text-sm leading-none font-medium">"Your stars"</legend>
                <div class="flex gap-1">
                    for n in 1..=MAX_STARS {
                        <button
                            type="button"
                            aria-label=(format!("{n} stars"))
                            class="text-3xl text-muted-foreground data-on:text-primary"
                            :data-on=$(stars.get() >= n)
                            :aria-pressed=$(if stars.get() == n {
                                "true"
                            } else {
                                "false"
                            })
                            @click=$(|_e| stars.set(n))
                        >
                            "★"
                        </button>
                    }
                </div>
            </fieldset>
            <input type="hidden" name="stars" :value=$(stars.get())>
            label(attrs: attributes! { for=(&body) }, "Your note")
            textarea(
                attrs: attributes! {
                    id=(&body)
                    name="body"
                    placeholder="What was fun, what was hard, what broke?"
                    required=""
                    @input=$(|e: Event| text.set(e.target.value))
                }
            )
            <p
                class="text-sm text-muted-foreground data-over:text-destructive"
                :data-over=$(text.get().len() > MAX_LEN)
            >
                $(text.get().len())
                " of 500 bytes"
            </p>
            button(
                attrs: attributes! {
                    type="submit"
                    :disabled=$({
                        let text = text.get();
                        if stars.get() == 0_i64 {
                            true
                        } else if text.len() > MAX_LEN {
                            true
                        } else {
                            text.trim().is_empty()
                        }
                    })
                },
                "Leave the note"
            )
        </form>
    })
}

/// The fields of the note form.
#[derive(Deserialize)]
struct NewNote {
    body: String,
    stars: i64,
}

/// Keeps a note on this page's board, then sends the browser back to the page.
#[route(POST)]
async fn add(cx: &Cx, Form(note): Form<NewNote>) -> Result<SeeOther> {
    let board = board(cx).await?;
    let body = notes::check(&note.body, note.stars).map_err(bad_request)?;
    notes::add(db(cx), board.number, body, note.stars).await?;
    // Back to the board, so that reloading the page doesn't send the note again.
    Ok(see_other(href!(page, number: board.number).resolve(cx)))
}
