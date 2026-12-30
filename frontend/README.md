# SSCA public website

Next.js 16.5.3, React 19.3.1, TypeScript and Tailwind CSS 4.3.3.
Motion and a locally owned shadcn/ui-style Radix button support the admission form.
Resolved dependencies are pinned in `package-lock.json`.

## Local preview

Follow [the enquiry runbook](../docs/admissions-runbook.md) to configure the
server-only gateway and start FastAPI/MySQL. Then run in this directory:

```powershell
npm run build
npm run start -- --hostname 127.0.0.1 --port 3100
```

Use `npm run dev` for frontend development and `npm run lint` for lint checks.
The form at `/admissions` requires the local backend and matching ignored gateway
configuration; it never returns a fake successful submission when the API fails.

## Source map

- `src/app`: explicit public routes, metadata, errors and same-origin enquiry gateway.
- `src/lib/academy.ts`: confirmed identity, branch names and provisional copy.
- `src/components/site.tsx`: shared header/footer and presentational components.
- `src/components/academy-page.tsx`: supporting pages and admission FAQs.
- `src/components/admission-form.tsx`: validated form, retry and receipt states.
- `src/components/ui/button.tsx`: locally owned reusable Radix/CVA button.
- `src/app/globals.css`: provisional palette, responsive layouts and focus styles.

Academy photos, coach credentials, achievements, facilities, fees and schedules
remain explicit placeholders until approved. Preview pages request no indexing.
No external font or image download is required for the build. Use synthetic test
details until the academy approves public contact and privacy arrangements.
