import reflex as rx

config = rx.Config(
    app_name="reflexapp",
    backend_host="127.0.0.1",
    state_manager_mode="memory",
    redis_token_expiration=8 * 60 * 60,
    show_built_with_reflex=False,
    disable_plugins=[rx.plugins.SitemapPlugin],
    plugins=[
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(appearance="light", accent_color="gray", gray_color="gray", radius="medium")
        ),
    ],
)
