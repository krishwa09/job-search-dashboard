import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Linkedin, UserRound, UsersRound } from 'lucide-react'
import { api, downloadExport } from '../api/client'
import { ContactCard } from '../components/ContactCard'
import { Callout, EmptyState, PageHeader, Spinner } from '../components/ui'

/** Shared implementation for "LinkedIn Contacts" and "HR & Recruiters". */
export function ContactsPage({ kind }: { kind: 'referral' | 'hr' }) {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [company, setCompany] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['contacts', kind],
    queryFn: () => api.contacts({ kind }),
  })
  const { data: settings } = useQuery({ queryKey: ['settings'], queryFn: api.settings })

  const remove = useMutation({
    mutationFn: (id: number) => api.deleteContact(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['contacts'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      qc.invalidateQueries({ queryKey: ['jobs'] })
    },
  })

  const companies = useMemo(
    () => Array.from(new Set((data ?? []).map((c) => c.company).filter(Boolean))).sort(),
    [data],
  )

  const rows = useMemo(() => {
    let items = data ?? []
    if (company) items = items.filter((c) => c.company === company)
    if (search) {
      const q = search.toLowerCase()
      items = items.filter(
        (c) => c.full_name.toLowerCase().includes(q) || c.designation.toLowerCase().includes(q),
      )
    }
    return items
  }, [data, company, search])

  const grouped = useMemo(() => {
    const map = new Map<string, typeof rows>()
    rows.forEach((c) => {
      const key = c.company || 'Company not stated'
      map.set(key, [...(map.get(key) ?? []), c])
    })
    return Array.from(map.entries()).sort((a, b) => b[1].length - a[1].length)
  }, [rows])

  const enrichmentOn = Object.values(settings?.enrichment ?? {}).some(Boolean)
  const isReferral = kind === 'referral'

  return (
    <div>
      <PageHeader
        title={isReferral ? 'LinkedIn Contacts' : 'HR & Recruiters'}
        subtitle={
          isReferral
            ? 'People at the hiring companies who can refer you, ranked by how useful the referral would be.'
            : 'Recruiters and HR contacts tied to the jobs you are tracking.'
        }
        actions={
          <button className="btn-ghost"
                  onClick={() => downloadExport(`${api.exportUrl('contacts', 'csv')}&kind=${kind}`, `${kind}-contacts.csv`)}>
            <Download className="h-4 w-4" /> Export CSV
          </button>
        }
      />

      {!enrichmentOn && (
        <div className="mb-5">
          <Callout tone="info" title="Contacts are never invented">
            No contact-lookup provider is connected, so this list only holds contacts you add
            yourself. Open any job → <strong>Contacts</strong> to use its ready-made LinkedIn
            searches and save who you find, or connect Proxycurl, People Data Labs or Hunter.io
            in <strong>Settings</strong> to populate it automatically.
          </Callout>
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input className="input max-w-xs" placeholder="Search name or designation…"
               value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="input h-[38px] w-auto py-0" value={company}
                onChange={(e) => setCompany(e.target.value)}>
          <option value="">All companies</option>
          {companies.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <span className="ml-auto text-sm text-ink-muted">
          {isLoading ? <Spinner /> : `${rows.length} ${rows.length === 1 ? 'contact' : 'contacts'}`}
        </span>
      </div>

      {!isLoading && rows.length === 0 ? (
        <EmptyState
          icon={isReferral ? <UsersRound className="h-8 w-8" /> : <UserRound className="h-8 w-8" />}
          title={isReferral ? 'No referral contacts saved yet' : 'No HR contacts saved yet'}
          body={
            <>
              Open a job, go to the <strong>Contacts</strong> tab, and either run a lookup or use the
              LinkedIn search links to find people and save them with <strong>Add contact</strong>.
            </>
          }
        />
      ) : (
        <div className="space-y-6">
          {grouped.map(([companyName, contacts]) => (
            <section key={companyName}>
              <h2 className="mb-2.5 flex items-center gap-2 text-sm font-bold text-ink">
                {isReferral ? <Linkedin className="h-4 w-4 text-brand-500" /> : <UserRound className="h-4 w-4 text-brand-500" />}
                {companyName}
                <span className="chip">{contacts.length}</span>
              </h2>
              <div className="grid gap-2.5 lg:grid-cols-2">
                {contacts.map((c) => (
                  <ContactCard key={c.id} contact={c} onDelete={(id) => remove.mutate(id)} />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  )
}

export function LinkedInContacts() { return <ContactsPage kind="referral" /> }
export function HRRecruiters() { return <ContactsPage kind="hr" /> }
