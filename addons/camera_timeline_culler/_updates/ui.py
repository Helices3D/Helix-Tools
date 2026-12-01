# SPDX-License-Identifier: GPL-3.0-or-later
"""Consistent sidebar layout shared by every tool, mirrored into each package."""
import textwrap

DOCS_BASE = "https://github.com/Helices3D/Helix-Tools/blob/main/"


def setup_layout(layout):
    layout.use_property_split = True
    layout.use_property_decorate = False
    return layout


def section(layout, title, icon="NONE", *, package, section_id, default_closed=False):
    """Draw a native collapsible header and return its boxed body when open.

    Native panels must be created on the full-width root layout. Keep the box
    inside the returned body, and let callers skip its controls when collapsed.
    ``package`` is the standalone package name, even in Blender extension namespaces.
    """
    header, body = layout.panel(f"helix_tools.{package}.{section_id}", default_closed=default_closed)
    header.label(text=title, icon=icon)
    return body.box().column() if body is not None else None


def primary(layout, operator, *, text=None, icon="NONE", enabled=True):
    """Draw a full-width main action and return its operator properties."""
    row = layout.row()
    row.enabled = enabled
    row.scale_y = 1.25
    kwargs = {"icon": icon}
    if text is not None:
        kwargs["text"] = text
    return row.operator(operator, **kwargs)


def status(layout, text, *, icon="NONE", details=None):
    row = layout.row()
    row.label(text=text, icon=icon)
    if details:
        row.operator(details, text="", icon='INFO')


def tool_header(layout, *, docs, menu=None, quick=None):
    """Header buttons in order: optional quick action, optional menu, docs."""
    if quick:
        layout.operator(quick[0], text="", icon=quick[1])
    if menu:
        layout.menu(menu, text="", icon='DOWNARROW_HLT')
    layout.operator("wm.url_open", text="", icon='HELP').url = DOCS_BASE + docs


def wrapped_label(layout, text, context, icon='NONE', width=None):
    """Keep workflow instructions readable in a narrow Blender sidebar."""
    width = width or max(24, int((getattr(context.region, 'width', 300) - 40) / 7))
    for index, line in enumerate(textwrap.wrap(str(text), width=width) or ['']):
        layout.label(text=line, icon=icon if index == 0 else 'NONE')
