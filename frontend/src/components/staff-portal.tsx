"use client";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { Button } from "@/components/ui/button";
import { branches } from "@/lib/academy";
import {
  date,
  label,
  staffRequest,
  StaffError,
  statuses,
  type EnquiryDetail,
  type EnquirySummary,
  type Session,
  type StaffUser,
} from "@/lib/staff-client";

type Page = {
  items: EnquirySummary[];
  total: number;
  page: number;
  limit: number;
};
export function StaffPortal() {
  const [user, setUser] = useState<StaffUser | null>(null);
  const [result, setResult] = useState<Page | null>(null);
  const [detail, setDetail] = useState<EnquiryDetail | null>(null);
  const [sessions, setSessions] = useState<Session[] | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [query, setQuery] = useState("");
  const requestSequences = useRef({ detail: 0, list: 0 });
  const detailHeading = useRef<HTMLHeadingElement>(null);
  const errorFeedback = useRef<HTMLParagraphElement>(null);
  const detailReference = detail?.reference;

  useEffect(() => {
    if (detailReference) detailHeading.current?.focus();
  }, [detailReference]);
  useEffect(() => {
    if (error) errorFeedback.current?.focus();
  }, [error]);

  const clearPrivateView = useCallback(() => {
    ++requestSequences.current.detail;
    ++requestSequences.current.list;
    setUser(null);
    setResult(null);
    setDetail(null);
    setSessions(null);
    setDetailLoading(false);
  }, []);

  const failed = useCallback(
    (error: unknown) => {
      if (error instanceof StaffError && error.status === 401) {
        clearPrivateView();
        window.location.replace("/staff/login");
        return;
      }
      if (error instanceof StaffError && error.status === 403) {
        clearPrivateView();
      }
      setError(
        error instanceof Error
          ? error.message
          : "The action failed. Please retry.",
      );
    },
    [clearPrivateView],
  );
  async function load(search = query, page = 1): Promise<void> {
    const sequence = ++requestSequences.current.list;
    setLoading(true);
    setError("");
    try {
      const next = await staffRequest<Page>("enquiries/search", "POST", {
        ...Object.fromEntries(new URLSearchParams(search)),
        page,
      });
      if (sequence !== requestSequences.current.list) return;
      const lastPage = Math.max(1, Math.ceil(next.total / next.limit));
      if (page > lastPage) return await load(search, lastPage);
      setResult(next);
    } catch (error) {
      if (sequence === requestSequences.current.list) failed(error);
    } finally {
      if (sequence === requestSequences.current.list) setLoading(false);
    }
  }
  useEffect(() => {
    let mounted = true;
    const pending = requestSequences.current;
    staffRequest<StaffUser>("auth/me")
      .then(async (info) => {
        if (!mounted) return;
        if (!info.can_manage_enquiries) {
          window.location.replace("/staff/academy");
          return;
        }
        setUser(info);
        const sequence = ++requestSequences.current.list;
        setLoading(true);
        const first = await staffRequest<Page>("enquiries/search", "POST", {
          page: 1,
        });
        if (mounted && sequence === requestSequences.current.list) {
          setResult(first);
          setLoading(false);
        }
      })
      .catch((error) => {
        if (mounted) {
          setLoading(false);
          failed(error);
        }
      });
    return () => {
      mounted = false;
      ++pending.list;
      ++pending.detail;
    };
  }, [failed]);
  async function select(reference: string) {
    const sequence = ++requestSequences.current.detail;
    setDetailLoading(true);
    setError("");
    setNotice("");
    setDetail(null);
    try {
      const selected = await staffRequest<EnquiryDetail>(
        `enquiries/${reference}`,
      );
      if (sequence === requestSequences.current.detail) {
        setDetail(selected);
      }
    } catch (error) {
      if (sequence === requestSequences.current.detail) failed(error);
    } finally {
      if (sequence === requestSequences.current.detail) setDetailLoading(false);
    }
  }
  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget),
      params = new URLSearchParams();
    for (const field of ["q", "status", "branch"]) {
      const value = String(data.get(field) || "").trim();
      if (value) params.set(field, value);
    }
    setQuery(params.toString());
    setNotice("");
    setDetail(null);
    setDetailLoading(false);
    ++requestSequences.current.detail;
    void load(params.toString());
  }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!detail || saving) return;
    const form = event.currentTarget,
      data = new FormData(form);
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const updated = await staffRequest<EnquiryDetail>(
        `enquiries/${detail.reference}`,
        "PATCH",
        {
          status: data.get("status"),
          note: String(data.get("note") || "").trim(),
          version: detail.version,
        },
      );
      setDetail(updated);
      form.reset();
      setNotice("Follow-up saved with your authenticated identity.");
      await load(query, result?.page || 1);
    } catch (error) {
      failed(error);
    } finally {
      setSaving(false);
    }
  }
  async function logout() {
    if (saving) return;
    setSaving(true);
    setError("");
    try {
      await staffRequest("auth/logout", "POST");
      clearPrivateView();
      window.location.replace("/staff/login");
    } catch (error) {
      if (error instanceof StaffError && error.status === 401) {
        clearPrivateView();
        window.location.replace("/staff/login");
      } else failed(error);
    } finally {
      setSaving(false);
    }
  }
  async function showSessions() {
    setError("");
    try {
      setSessions(await staffRequest<Session[]>("auth/sessions"));
    } catch (error) {
      failed(error);
    }
  }
  async function revoke(session_id: string | null) {
    setSaving(true);
    setError("");
    try {
      const response = await staffRequest<{ signed_out: boolean }>(
        "auth/sessions/revoke",
        "POST",
        { session_id },
      );
      if (response.signed_out) {
        clearPrivateView();
        window.location.replace("/staff/login");
      } else await showSessions();
    } catch (error) {
      failed(error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="shell staff-shell">
      <div className="staff-top">
        <div>
          <p className="eyebrow">SSCA staff portal</p>
          <h1>Admission enquiries</h1>
          <p>
            {user
              ? `Signed in as ${user.username} · ${user.roles.join(", ")}`
              : error
                ? "Staff access required."
                : "Checking your staff session…"}
          </p>
        </div>
        <div className="actions">
          <Button
            variant="outline"
            onClick={showSessions}
            disabled={!user || saving}
          >
            My sessions
          </Button>
          <Button onClick={logout} disabled={saving}>
            Sign out
          </Button>
        </div>
      </div>
      {error && (
        <p
          role="alert"
          className="form-error"
          ref={errorFeedback}
          tabIndex={-1}
        >
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="staff-notice">
          {notice}
        </p>
      )}
      {user && (
        <>
          <p className="small-note">
            Enquiries are not player registrations. Contact details are for
            authorised academy follow-up. Times below are in IST.
          </p>
          {sessions && (
            <section
              className="card staff-sessions"
              aria-labelledby="sessions-title"
            >
              <div className="staff-top">
                <h2 id="sessions-title">Your active sessions</h2>
                <Button variant="outline" onClick={() => setSessions(null)}>
                  Close sessions
                </Button>
              </div>
              <ul>
                {sessions.map((session) => (
                  <li key={session.id}>
                    <span>
                      {session.current ? "This session" : "Another session"} ·
                      Created {date(session.created_at)} · Expires{" "}
                      {date(session.expires_at)}
                    </span>
                    <Button
                      variant="outline"
                      disabled={saving}
                      onClick={() => revoke(session.id)}
                    >
                      {session.current
                        ? "Sign out this session"
                        : "Revoke session"}
                    </Button>
                  </li>
                ))}
              </ul>
              <Button disabled={saving} onClick={() => revoke(null)}>
                Sign out everywhere
              </Button>
            </section>
          )}
          <form className="staff-filters" onSubmit={filter}>
            <fieldset disabled={loading || saving}>
              <div className="staff-filter-grid">
                <label htmlFor="q">
                  Find an enquiry
                  <input
                    id="q"
                    name="q"
                    maxLength={100}
                    placeholder="Name, email or reference"
                  />
                </label>
                <label htmlFor="filter-status">
                  Status
                  <select id="filter-status" name="status">
                    <option value="">All statuses</option>
                    {statuses.map((status) => (
                      <option key={status} value={status}>
                        {label(status)}
                      </option>
                    ))}
                  </select>
                </label>
                <label htmlFor="filter-branch">
                  Branch
                  <select id="filter-branch" name="branch">
                    <option value="">All branches</option>
                    {[...branches, "Not sure yet"].map((branch) => (
                      <option key={branch}>{branch}</option>
                    ))}
                  </select>
                </label>
                <Button type="submit" disabled={loading || saving}>
                  Apply filters
                </Button>
              </div>
            </fieldset>
          </form>
          <div className="staff-columns">
            <section aria-labelledby="enquiry-list-heading" aria-busy={loading}>
              <div className="staff-top">
                <h2 id="enquiry-list-heading">
                  {result
                    ? `${result.total} ${result.total === 1 ? "enquiry" : "enquiries"}`
                    : "Loading enquiries…"}
                </h2>
                <Button
                  variant="outline"
                  onClick={() => load(query, result?.page || 1)}
                  disabled={loading || saving}
                >
                  Refresh list
                </Button>
              </div>
              {result?.items.length === 0 && (
                <div className="information-note">
                  <h3>No enquiries found</h3>
                  <p>
                    Try another filter, or return after a new enquiry arrives.
                  </p>
                </div>
              )}
              <ul className="enquiry-list">
                {result?.items.map((item) => (
                  <li key={item.reference}>
                    <button
                      type="button"
                      disabled={saving}
                      className={`enquiry-select ${detail?.reference === item.reference ? "selected" : ""}`}
                      onClick={() => select(item.reference)}
                    >
                      <span className="tag">{label(item.status)}</span>
                      <strong>{item.contact_name}</strong>
                      <span>
                        {item.preferred_branch} · {date(item.created_at)}
                      </span>
                      <span className="reference">{item.reference}</span>
                    </button>
                  </li>
                ))}
              </ul>
              {result && (
                <div className="actions">
                  <Button
                    variant="outline"
                    disabled={loading || saving || result.page <= 1}
                    onClick={() => load(query, result.page - 1)}
                  >
                    Previous
                  </Button>
                  <span>
                    Page {result.page} of{" "}
                    {Math.max(1, Math.ceil(result.total / result.limit))}
                  </span>
                  <Button
                    variant="outline"
                    disabled={
                      loading ||
                      saving ||
                      result.page * result.limit >= result.total
                    }
                    onClick={() => load(query, result.page + 1)}
                  >
                    Next
                  </Button>
                </div>
              )}
            </section>
            <section
              className="card staff-detail"
              aria-busy={detailLoading}
              aria-label="Selected enquiry"
            >
              {detailLoading ? (
                <p role="status">Loading enquiry details…</p>
              ) : !detail ? (
                <>
                  <h2>Select an enquiry</h2>
                  <p>
                    View contact details, record a follow-up and review the full
                    history.
                  </p>
                </>
              ) : (
                <>
                  <div className="staff-top">
                    <h2 ref={detailHeading} tabIndex={-1}>
                      {detail.contact_name}
                    </h2>
                    <Button
                      variant="outline"
                      onClick={() => select(detail.reference)}
                      disabled={saving}
                    >
                      Reload enquiry
                    </Button>
                  </div>
                  <p className="reference">{detail.reference}</p>
                  <dl className="enquiry-facts">
                    <dt>Email</dt>
                    <dd>{detail.email}</dd>
                    <dt>Phone</dt>
                    <dd>{detail.phone || "Not provided"}</dd>
                    <dt>Branch</dt>
                    <dd>{detail.preferred_branch}</dd>
                    <dt>Status</dt>
                    <dd>{label(detail.status)}</dd>
                    <dt>Received</dt>
                    <dd>{date(detail.created_at)}</dd>
                    <dt>Consent</dt>
                    <dd>
                      {detail.consent_version} · {date(detail.consent_at)}
                    </dd>
                  </dl>
                  <h3>Enquiry message</h3>
                  <p className="preserve-text">
                    {detail.message || "No message provided."}
                  </p>
                  <form
                    key={`${detail.reference}-${detail.version}`}
                    onSubmit={save}
                  >
                    <fieldset disabled={saving}>
                      <legend>Record a follow-up</legend>
                      <label htmlFor="update-status">
                        Status
                        <select
                          id="update-status"
                          name="status"
                          defaultValue={detail.status}
                        >
                          {statuses.map((status) => (
                            <option key={status} value={status}>
                              {label(status)}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label htmlFor="followup-note">
                        Follow-up note
                        <textarea
                          id="followup-note"
                          name="note"
                          required
                          minLength={3}
                          maxLength={1000}
                          rows={4}
                        />
                      </label>
                      <p className="small-note">
                        Record confirmed actions only. Do not include passwords,
                        medical details or unnecessary child information. Your
                        account name is recorded automatically.
                      </p>
                      <Button type="submit" disabled={saving}>
                        {saving ? "Saving…" : "Save follow-up"}
                      </Button>
                    </fieldset>
                  </form>
                  <h3 className="history-title">Follow-up history</h3>
                  <ol className="enquiry-history">
                    {detail.history.map((event) => (
                      <li key={event.id}>
                        <strong>{label(event.status)}</strong>
                        <p className="preserve-text">{event.note}</p>
                        <span>
                          {event.actor} ·{" "}
                          {event.actor_user_id
                            ? "Authenticated staff"
                            : event.actor === "public-enquiry"
                              ? "Website submission"
                              : "Local operator record"}{" "}
                          · {date(event.created_at)}
                        </span>
                      </li>
                    ))}
                  </ol>
                </>
              )}
            </section>
          </div>
        </>
      )}
      <noscript>
        JavaScript is required for the protected staff application. No enquiry
        records are included in this page without authentication.
      </noscript>
    </section>
  );
}
