# Accessibility

Target WCAG 2.2 AA. Use landmarks, skip links, logical headings, native labelled controls, visible focus, keyboard navigation, reduced motion, clear dialog exit, accessible authentication and error/status announcements. Use meaningful alt and captions, text equivalents for maps and statistics, 200% zoom and narrow reflow. Test contrast and target sizes. Verify core operations with JS off. Run axe across route families and all 20 pages, then manually test keyboard, zoom, mobile and NVDA on Windows. Record each failed criterion and fix before release. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Local verification

The Edge axe-core 4.11.2 check covers the 20 authenticated profile pages
and 20 core and policy-draft routes with synthetic fixtures. It checks
WCAG A and AA tags through 2.2, one top-level heading per page, 320 CSS
pixel reflow, keyboard skip-link focus and a 200% CSS zoom check on the
landing page. The Home template now provides a member heading.

Set `LOKAM_AXE_SCRIPT` to the verified axe-core browser script and run
`uv run --locked --with playwright --env-file .env pytest -q -k lok_063`.
The automated sample does not establish manual NVDA review, browser zoom
across all content states, or staging conformance. Record those reviews
with the deployed revision before release.
