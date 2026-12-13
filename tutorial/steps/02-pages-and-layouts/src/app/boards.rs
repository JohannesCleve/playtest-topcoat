use topcoat::{
    Result,
    context::Cx,
    metadata::Metadata,
    router::page,
    view::{View, view},
};

#[page(with(Metadata::new().title("Boards | Plus Out playtest")))]
pub async fn page(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"Boards"</h1>
        <ul>
            for number in 1..=5 {
                <li>
                    "Board "
                    (number)
                </li>
            }
        </ul>
    })
}
