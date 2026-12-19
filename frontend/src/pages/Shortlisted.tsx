import { Link } from 'react-router-dom'
import { JobBoard } from '../components/JobBoard'
import { PageHeader } from '../components/ui'

export default function Shortlisted() {
  return (
    <div>
      <PageHeader
        title="Shortlisted Jobs"
        subtitle="Jobs you have marked as worth applying to. Tick Mark as Applied when you send the application."
      />
      <JobBoard
        baseQuery={{ shortlisted: true }}
        emptyTitle="Nothing shortlisted yet"
        emptyBody={
          <>Open any job from <Link to="/discover" className="link">Discover Jobs</Link> and set its
          status to <strong>Shortlisted</strong> to park it here.</>
        }
      />
    </div>
  )
}
