mod about;
mod boards;

use topcoat::{
    Error, Result,
    asset::{AssetBundle, RouterBuilderAssetExt, asset},
    context::Cx,
    metadata::Metadata,
    router::{
        HrefTarget, Router, Slot, StatusCode, error::NotFoundError, href, layout, module_router,
        not_found, page,
    },
    view::{View, component, error_boundary, view},
};

/// Builds the application's router.
pub fn router() -> Router {
    // The pages and layouts of this module and its submodules, with paths derived
    // from the module tree.
    module_router!()
        .assets(AssetBundle::load().unwrap())
        .build()
}

not_found!();

#[layout(with(Metadata::new().title("Plus Out playtest")))]
async fn root(cx: &Cx, slot: Slot<'_>) -> Result<impl View> {
    Ok(view! {
        <!DOCTYPE html>
        <html lang="en">
            <head>
                topcoat::metadata::tags()
                <link rel="stylesheet" href=(asset!("styles.css"))>
                topcoat::dev::script()
            </head>
            <body>
                <header>
                    <a href=(href!(home))>"Plus Out playtest"</a>
                    menu()
                </header>
                <main>
                    error_boundary(fallback: |error| page_not_found(cx, error), (slot))
                </main>
            </body>
        </html>
    })
}

/// The page for an address the site doesn't have. Any other error goes on to
/// the router.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<NotFoundError>().is_none() {
        return Err(error);
    }
    Ok(view! {
        (StatusCode::NOT_FOUND)
        <h1>"Page not found"</h1>
        <p>"Check the address, or pick a page above."</p>
    })
}

/// The pages in the header, each with its label.
const MENU: &[(&str, &(dyn HrefTarget + Sync))] =
    &[("Boards", &boards::page), ("About", &about::page)];

/// The header's links, with the link to the page you're on marked.
#[component]
async fn menu(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <nav>
            for (label, target) in MENU {
                let link = href!(*target);
                let current = link.is_current(cx);
                <a href=(link) aria-current=(current.then_some("page"))>(*label)</a>
            }
        </nav>
    })
}

#[page]
async fn home(cx: &Cx) -> Result<impl View> {
    Ok(view! {
        <h1>"Plus Out playtest"</h1>
        <p>
            "Played Plus Out? Leave a note about what was fun, what was hard and what broke."
        </p>
        <p>"A page for every board is coming soon."</p>
    })
}
