import { Link } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { Accordion, Badge, Button, Card } from '../components'

const HOW_IT_WORKS = [
  {
    step: '01',
    title: 'Upload your resume',
    description:
      'Submit a text-based PDF or DOCX (up to 5 MB). Your file is validated locally before any analysis.',
  },
  {
    step: '02',
    title: 'Privacy masking first',
    description:
      'Emails, phone numbers, URLs, addresses, dates of birth, and names are masked before scoring runs.',
  },
  {
    step: '03',
    title: 'Advisory alignment report',
    description:
      'Review requirement evidence, matched skills, and missing must-haves—without ever auto-rejecting anyone.',
  },
]

const WHAT_WE_CHECK = [
  {
    title: 'Skills match',
    badge: 'Lexicon',
    description:
      'Detects canonical skills and common aliases (such as PostgreSQL/psql or Kubernetes/k8s) weighted by importance.',
  },
  {
    title: 'Experience evidence',
    badge: 'Semantic',
    description:
      'Finds the strongest lines in your experience and projects that demonstrate each job requirement.',
  },
  {
    title: 'Missing must-haves',
    badge: 'Gaps',
    description:
      'Highlights required skills from the job description that were not found in your resume text.',
  },
  {
    title: 'Clarity',
    badge: 'Quality',
    description:
      'Checks text extraction quality and formatting signals so scanned or unreadable files are caught early.',
  },
]

const FAQS = [
  {
    question: 'Is it private?',
    answer:
      'Yes. TalentLens runs locally with no external third-party AI APIs, and personal identifiers (email, phone, address, links, DOB, and name) are masked before scoring.',
  },
  {
    question: 'Who sees my resume?',
    answer:
      'When you apply to a job, only authorized recruiters for that role can review your application. Private Resume Self-Checks are never stored in company job pipelines.',
  },
  {
    question: 'Does it decide hiring?',
    answer:
      'No. Automated scores and flags are strictly advisory. A human recruiter makes every hiring decision and never auto-rejects candidates based on a score.',
  },
  {
    question: 'Accepted files?',
    answer:
      'Text-based PDF (.pdf) and Word (.docx) files up to 5 MB are accepted. Avoid image-only scans so text can be extracted cleanly.',
  },
]

export default function HomePage() {
  const { role } = useAuth()
  const checkResumePath = role === 'candidate' ? '/candidate/self-check' : '/login'

  return (
    <div className="space-y-12 py-4">
      {/* Hero */}
      <section className="mx-auto max-w-3xl text-center">
        <Badge variant="info" className="mb-4">
          Local-first &amp; PII-masked
        </Badge>
        <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground sm:text-5xl">
          Understand how your resume aligns before you apply
        </h1>
        <p className="mx-auto mt-4 max-w-2xl text-base text-muted-foreground sm:text-lg">
          TalentLens checks skill coverage, requirement evidence, and document clarity locally—while
          keeping your personal details masked before scoring.
        </p>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link to={checkResumePath}>
            <Button variant="primary" size="lg">
              Check my resume
            </Button>
          </Link>
          <Link to="/jobs">
            <Button variant="secondary" size="lg">
              View open jobs
            </Button>
          </Link>
        </div>

        <p className="mt-4 text-xs text-muted-foreground">
          Privacy reassurance: No resume text is sent to external third-party APIs.
        </p>
      </section>

      {/* Human Decision Policy */}
      <section
        aria-label="Human decision policy"
        className="mx-auto max-w-4xl rounded-xl border border-primary/30 bg-card px-5 py-4 text-center shadow-sm"
      >
        <p className="text-sm font-medium text-foreground">
          A human makes every hiring decision. Automated scores and flags are advisory only and never
          auto-reject any candidate.
        </p>
      </section>

      {/* How it works (3 steps) */}
      <section aria-labelledby="how-it-works-heading" className="space-y-4">
        <div className="text-center">
          <h2 id="how-it-works-heading" className="font-heading text-2xl font-bold text-foreground">
            How it works
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Three transparent steps from upload to advisory review.
          </p>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {HOW_IT_WORKS.map((item) => (
            <Card key={item.step}>
              <span className="font-mono text-xs font-semibold text-primary">STEP {item.step}</span>
              <h3 className="mt-2 font-heading text-base font-semibold text-foreground">
                {item.title}
              </h3>
              <p className="mt-1.5 text-sm text-muted-foreground">{item.description}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* What we check (4 groups) */}
      <section aria-labelledby="what-we-check-heading" className="space-y-4">
        <div className="text-center">
          <h2 id="what-we-check-heading" className="font-heading text-2xl font-bold text-foreground">
            What we check
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Four clear signals to help candidates and recruiters spot strengths and gaps.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {WHAT_WE_CHECK.map((item) => (
            <Card key={item.title}>
              <Badge variant="neutral">{item.badge}</Badge>
              <h3 className="mt-3 font-heading text-base font-semibold text-foreground">
                {item.title}
              </h3>
              <p className="mt-1.5 text-sm text-muted-foreground">{item.description}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* FAQ Accordion */}
      <section aria-labelledby="faq-heading" className="mx-auto max-w-3xl space-y-4">
        <div className="text-center">
          <h2 id="faq-heading" className="font-heading text-2xl font-bold text-foreground">
            Frequently asked questions
          </h2>
        </div>
        <div className="space-y-2">
          {FAQS.map((faq) => (
            <Accordion key={faq.question} title={faq.question}>
              <p className="text-sm text-muted-foreground">{faq.answer}</p>
            </Accordion>
          ))}
        </div>
      </section>
    </div>
  )
}
