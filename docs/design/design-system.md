# HotelHub design system

This design guide describes the intended visual direction for the completed UI/UX design. The [Figma Design](https://www.figma.com/design/lYgTbkH7bAl2RAmJgGETeu/HotelHub---UI-UX-Design) contains the design frames; [Figma Make](https://www.figma.com/make/WfXonZJRYKgkUtyxnOVAjo/Hotel-Booking-Website--Copy-) is an interactive mock frontend prototype. The prototype is a design reference, not the production application. The [requirements](../requirements.md), [architecture](../architecture.md) and [API contract](../api.md) remain authoritative for behavior.

## Visual identity

HotelHub should feel like a premium boutique hotel: calm, welcoming and refined. Use generous whitespace, restrained decorative details, natural hotel photography and a clear hierarchy. Pair expressive serif headings with practical sans-serif text. Keep customer and administrative workflows legible and efficient.

## Color palette

| Token | Hex | Intended use |
| --- | --- | --- |
| Forest | `#203C32` | Primary brand color, headings, navigation and primary actions where contrast permits. |
| Sage | `#708B78` | Secondary surfaces, borders and accents; check contrast before use as text. |
| Gold | `#C5A578` | Restrained decorative accents and highlights; do not rely on gold alone to convey meaning. |
| Ivory | `#F7F6F2` | Warm page and section backgrounds. |
| White | `#FFFFFF` | Cards, dialogs and clear content surfaces. |
| Charcoal | `#202923` | Primary body text and readable labels. |

Use semantic success, warning and error treatments with a text label or icon as well as color. Check actual foreground/background combinations before use; the listed brand colors alone do not guarantee accessible contrast.

## Typography and spacing

- **Playfair Display:** prominent page titles, section headings and editorial hotel content. Provide a serif fallback.
- **Inter:** body copy, forms, buttons, tables, data and navigation. Provide a sans-serif fallback.
- Use a consistent type hierarchy, readable line height and limited font weights. Keep long descriptions and table values in Inter; avoid relying on uppercase or letter spacing to create hierarchy.
- Use a consistent 4 px spacing base, with 8, 16, 24, 32 and 48 px steps as practical starting points. Group related controls closely and leave larger gaps between sections. Adapt spacing to content and screen size.

## Reusable components

| Component | Guidance |
| --- | --- |
| Buttons | Use a clearly distinguished primary action, quieter secondary action and an explicit destructive treatment for cancellation or deletion. Provide default, hover, focus, disabled and loading states. |
| Inputs | Use persistent labels, clear date and quantity formats, helpful instructions and field-level error text. Inputs must retain entered values when validation fails. |
| Cards | Reuse room cards with photo, category, capacity, relevant amenities, price context and a detail action; use summary cards for account and dashboard metrics. |
| Tables | Use consistent column headings, readable values, status labels and row actions. Support pagination, loading, empty and error states where applicable. |
| Navigation | Provide public, customer and administrator navigation appropriate to the signed-in role, plus a visible current location. Protected actions remain controlled by the server. |
| Status labels | Show the booking status in text: Pending, Confirmed, CheckedIn, Completed or Cancelled. Color and icons are supplementary. |
| Charts | Give each administrative report a clear title, period, labels and units. Provide an equivalent text or table representation; do not use color as the only distinction. |
| Dialogs | Use a clear title, concise context and explicit confirm/cancel actions. Highlight consequences for destructive operations and display server errors without losing context. |

## Responsive behavior

Design for desktop, tablet and mobile widths. Reflow columns and room cards into fewer columns as space decreases; stack forms and booking summaries when needed. Keep navigation usable on small screens. For dense administrative tables, use a readable responsive presentation or horizontal scrolling without clipping controls. Preserve access to every action and keep touch targets comfortably sized.

## Accessibility

- Aim for WCAG 2.2 AA: at least 4.5:1 contrast for normal text, 3:1 for large text and relevant UI boundaries; verify the actual color combinations and component states.
- Support keyboard-only use, logical focus order and a clearly visible focus indicator. Dialogs receive focus when opened, keep focus within the dialog while open, support Escape where appropriate and restore focus to the trigger on close.
- Use semantic headings, links, buttons, tables and form labels. Associate error messages and instructions with their fields and announce important status changes to assistive technology.
- Provide meaningful alternative text for informative room photographs; mark purely decorative images accordingly. Give icon-only controls accessible names.
- Support text resizing and reflow without loss of information; respect reduced-motion preferences for nonessential animation.
- Provide visible loading, empty, success and error states. Never rely on hover or color alone to communicate an action or status.
