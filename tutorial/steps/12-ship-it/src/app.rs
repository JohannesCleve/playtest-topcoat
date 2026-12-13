mod about;
mod boards;
mod inbox;
mod sign_in;
mod sign_out;

use sqlx::PgPool;
use topcoat::{
    Error, Result,
    asset::{AssetBundle, RouterBuilderAssetExt},
    context::Cx,
    cookie::CookieLayer,
    font::{Font, fontsource::fontsource_font},
    metadata::Metadata,
    router::{
        HrefTarget, Router, RouterBuilderDiscoverExt, Slot, StatusCode,
        error::{NotFoundError, RedirectError},
        href, layout, module_router, not_found, page, request,
    },
    runtime::RuntimeLayer,
    tailwind,
    view::{View, component, error_boundary, view},
};

use crate::components::button::{ButtonSize, ButtonVariant, button_variants};

/// Plus Out's font, served with the site's other assets.
const FREDOKA: Font = fontsource_font!(FREDOKA, weight: [400, 500, 600], host: Asset);

/// Builds the application's router, which shares the database with every request.
pub fn router(db: PgPool) -> Router {
    // The pages and layouts of this module and its submodules, with paths derived
    // from the module tree.
    module_router!()
        .with(db)
        .discover()
        .assets(assets())
        .layer(RuntimeLayer::new())
        .layer(CookieLayer::new())
        .build()
}

/// The site's assets: the bundle beside the program, where `topcoat dev` puts it,
/// or else the `assets` folder that a release build is bundled into.
fn assets() -> AssetBundle {
    AssetBundle::load()
        .or_else(|_| AssetBundle::load_dir("assets"))
        .expect("no asset bundle beside the program or in ./assets")
}

not_found!();

#[layout(with(Metadata::new().title("Plus Out playtest")))]
async fn root(cx: &Cx, slot: Slot<'_>) -> Result<impl View> {
    Ok(view! {
        <!DOCTYPE html>
        <html lang="en">
            <head>
                topcoat::metadata::tags()
                <link rel="stylesheet" href=(tailwind::stylesheet!())>
                topcoat::font::link(font: FREDOKA)
                topcoat::runtime::script()
                topcoat::dev::script()
            </head>
            <body>
                <header
                    class="mx-auto flex max-w-2xl items-center justify-between border-b border-border px-4 py-6"
                >
                    <a href=(href!(home)) class="text-xl font-semibold">
                        "Plus Out playtest"
                    </a>
                    menu()
                </header>
                <main class="mx-auto max-w-2xl space-y-4 px-4 py-10">
                    error_boundary(fallback: |error| page_not_found(cx, error), (slot))
                </main>
            </body>
        </html>
    })
}

/// The page for an address the site doesn't have. A redirect goes on to the
/// router as it is, and any other error is printed in the terminal first.
fn page_not_found(cx: &Cx, error: Error) -> Result<impl View> {
    if error.downcast_ref::<RedirectError>().is_some() {
        return Err(error);
    }
    if error.downcast_ref::<NotFoundError>().is_none() {
        eprintln!("  {} failed: {error}", request::uri(cx));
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
        <nav class="flex gap-6">
            for (label, target) in MENU {
                let link = href!(*target);
                let current = link.is_current(cx);
                <a
                    href=(link)
                    aria-current=(current.then_some("page"))
                    class="text-muted-foreground hover:text-foreground aria-[current=page]:text-primary"
                >
                    (*label)
                </a>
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
        <p>"Every board has a page of its own, where its notes will go."</p>
        <a
            href=(href!(boards::page))
            class=(button_variants(ButtonVariant::Primary, ButtonSize::Lg))
        >
            "See the boards"
        </a>
    })
}
