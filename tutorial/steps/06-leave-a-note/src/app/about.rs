use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

#[page(with(Metadata::new().title("About | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"About this playtest"</h1>
        <p>
            "Plus Out is a puzzle game that isn't finished yet. This site is where the people who play it tell its maker what they found."
        </p>
        <p>
            "A useful note says what you tried, what you expected and what happened instead."
        </p>
    })
}
