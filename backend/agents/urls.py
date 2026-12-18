from allauth.idp.oidc import views as idp_views
from django.urls import include, path

from agents import idp, mcp

urlpatterns = [
    path("mcp", mcp.endpoint, name="mcp"),
    path(".well-known/oauth-protected-resource/mcp", mcp.protected_resource),
    path(".well-known/oauth-protected-resource", mcp.protected_resource),
    # RFC 8414 discovery, which MCP clients try before OpenID Connect discovery.
    path(
        ".well-known/oauth-authorization-server",
        idp.in_auth_scope(idp_views.configuration),
    ),
    # allauth's IdP under the names it reverses ("idp:oidc:...").
    path("", include(([path("", include((idp.urlpatterns, "oidc")))], "idp"))),
]
