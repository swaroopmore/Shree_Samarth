# Staff portal browser verification

## Scope and authorisation

The user explicitly approved creating a temporary admin account, testing the
signed-in local portal, and removing the account and synthetic data afterwards.
The browser checks use synthetic records only. They do not create a permanent
owner account, send messages, confirm real trials or register players.

## Completed checks

- Successful login and protected enquiry loading.
- Desktop layout at 1440 × 1000 and mobile layout at 390 × 844.
- Mobile document width equals viewport width; no horizontal overflow observed.
- Email/name/reference search and combined branch/status filters.
- Empty results and singular `1 enquiry` wording.
- Details, consent information, missing-phone display and persisted history.
- Status/note updates attributed to the signed-in account.
- Concurrent edits across two tabs: stale versions are rejected and the unsaved
  note stays available; reloading recovers the latest saved version.
- Keyboard focus moves to loaded details and to visible error feedback.
- Next/Previous pagination with 25 synthetic records.
- Updating all remaining entries on a filtered last page returns the list to
  a valid page instead of displaying an empty, out-of-range page.
- Session listing and revoking another own session while retaining the current one.
- Normal logout and denial of subsequent private reads.
- Navigating back after logout revalidates access without showing enquiry records.
- The test session renewed automatically after its access token expired; the
  corresponding refresh audit event and unchanged absolute session lifetime were verified.

## Fixes made during review

`staff-portal.tsx` now focuses details after React commits the rendered heading,
focuses errors so they are visible on mobile, handles singular enquiry counts,
ignores stale list/detail responses, clears cancelled detail-loading state,
returns to the last valid page after updates, and clears its private view when
signing out or losing access.

`staff-server.ts` distinguishes a fully logged-out write request (401) from an
authenticated request with missing/invalid CSRF protection (403). This prevents
another logged-out tab from getting stuck on a CSRF error instead of sign-in.
The same-origin check still runs first, and the CSRF check still protects
requests that have session cookies.

## Final checks and cleanup

The final sign-out-everywhere and logged-out cross-tab recheck, final build/lint
results and verified fixture cleanup are recorded here when completed.
