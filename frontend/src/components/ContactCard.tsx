import { Linkedin, Mail, Phone, ShieldCheck, Trash2, UserRound } from 'lucide-react'
import type { Contact } from '../api/types'
import { NA, initials } from '../lib/format'

/** Renders one contact. Any field the provider did not return shows as
 *  "Not Available" — never a guess. */
export function ContactCard({
  contact, onDelete, compact,
}: { contact: Contact; onDelete?: (id: number) => void; compact?: boolean }) {
  const hasLinkedIn = Boolean(contact.linkedin_url)
  return (
    <div className="rounded-xl2 border border-hair bg-surface p-3.5">
      <div className="flex items-start gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-50 text-xs font-bold text-brand-600">
          {contact.full_name ? initials(contact.full_name) : <UserRound className="h-4 w-4" />}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="truncate text-sm font-semibold text-ink">
                  {contact.full_name || NA}
                </span>
                {contact.verified && (
                  <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-state-goodInk" aria-label="Source verified" />
                )}
              </div>
              <div className="truncate text-xs text-ink-muted">
                {contact.designation || NA}
                {contact.company ? ` · ${contact.company}` : ''}
              </div>
            </div>
            {onDelete && (
              <button
                onClick={() => onDelete(contact.id)}
                className="shrink-0 rounded p-1 text-ink-faint hover:bg-plane hover:text-state-critical"
                aria-label={`Remove ${contact.full_name || 'contact'}`}
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {!compact && contact.relevance && (
            <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{contact.relevance}</p>
          )}

          <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs">
            {hasLinkedIn ? (
              <a href={contact.linkedin_url} target="_blank" rel="noreferrer"
                 className="link inline-flex items-center gap-1 font-medium">
                <Linkedin className="h-3.5 w-3.5" /> LinkedIn profile
              </a>
            ) : (
              <span className="inline-flex items-center gap-1 text-ink-faint">
                <Linkedin className="h-3.5 w-3.5" /> {NA}
              </span>
            )}
            {contact.email ? (
              <a href={`mailto:${contact.email}`} className="link inline-flex items-center gap-1">
                <Mail className="h-3.5 w-3.5" /> {contact.email}
              </a>
            ) : (
              <span className="inline-flex items-center gap-1 text-ink-faint">
                <Mail className="h-3.5 w-3.5" /> {NA}
              </span>
            )}
            {contact.phone ? (
              <a href={`tel:${contact.phone}`} className="link inline-flex items-center gap-1">
                <Phone className="h-3.5 w-3.5" /> {contact.phone}
              </a>
            ) : (
              <span className="inline-flex items-center gap-1 text-ink-faint">
                <Phone className="h-3.5 w-3.5" /> {NA}
              </span>
            )}
          </div>

          {!compact && (
            <p className="mt-2 text-[11px] text-ink-faint">
              Source: {contact.source_detail || contact.source}
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
