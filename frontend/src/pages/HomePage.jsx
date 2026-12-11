
import { Link } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { Accordion, Badge, Button } from '../components'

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
    number: '01',
    description:
      'Detects canonical skills and common aliases (such as PostgreSQL/psql or Kubernetes/k8s) weighted by importance.',
  },
  {
    title: 'Experience evidence',
    badge: 'Semantic',
    number: '02',
    description:
      'Finds the strongest lines in your experience and projects that demonstrate each job requirement.',
  },
  {
    title: 'Missing must-haves',
    badge: 'Gaps',
    number: '03',
    description:
      'Highlights required skills from the job description that were not found in your resume text.',
  },
  {
    title: 'Clarity',
    badge: 'Quality',
    number: '04',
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

const FEATURE_ICONS = {
  skills: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <path d="m12 3 2.3 5.2L20 10l-5.7 1.8L12 17l-2.3-5.2L4 10l5.7-1.8L12 3Z" />
      <path d="m19 15 1.2 2.5L23 19l-2.8 1.2L19 23l-1.2-2.8L15 19l2.8-1.5L19 15Z" />
    </svg>
  ),
  experience: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <rect x="3" y="7" width="18" height="14" rx="2" />
      <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12h18M10 12v2h4v-2" />
    </svg>
  ),
  gaps: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 8v5M12 16.5h.01" />
    </svg>
  ),
  clarity: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
      <path d="M7 3h7l5 5v13H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" />
      <path d="M14 3v6h5M9 14h6M9 18h6" />
    </svg>
  ),
}

const FEATURE_KEYS = ['skills', 'experience', 'gaps', 'clarity']

function ArrowIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4">
      <path d="M5 12h14m-6-6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function CheckIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
      <path d="m5 12 4 4L19 6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export default function HomePage() {
  const { role } = useAuth()
  const checkResumePath = role === 'candidate' ? '/candidate/self-check' : '/login'

  return (
    <div className="space-y-24 pb-12 pt-4 sm:space-y-28">

      {/* HERO */}
      <section className="relative isolate overflow-hidden rounded-[2rem] border border-blue-100/80 bg-gradient-to-br from-white via-blue-50/60 to-indigo-50/80 px-6 py-16 shadow-[0_20px_70px_rgba(37,99,235,0.07)] sm:px-10 sm:py-20 lg:px-16 lg:py-24">
        <div className="pointer-events-none absolute -right-28 -top-32 -z-10 h-96 w-96 rounded-full bg-blue-300/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-40 -left-20 -z-10 h-96 w-96 rounded-full bg-indigo-300/20 blur-3xl" />

        <div className="grid items-center gap-14 lg:grid-cols-[1.05fr_0.95fr]">

          {/* Hero text */}
          <div>
            <Badge variant="info" className="mb-6">
              <span className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full bg-blue-500" />
              Privacy-first intelligent screening
            </Badge>

            <h1 className="max-w-2xl font-heading text-4xl font-extrabold leading-[1.12] tracking-tight text-slate-950 sm:text-5xl lg:text-[3.7rem]">
              Your resume.
              <br />
              Your potential.
              <br />
              <span className="bg-gradient-to-r from-blue-600 to-indigo-600 bg-clip-text text-transparent">
                Better understood.
              </span>
            </h1>

            <p className="mt-6 max-w-xl text-base leading-8 text-slate-600 sm:text-lg">
              Understand how your resume aligns with job requirements.
              Discover your strengths, identify missing skills and improve
              your application — with privacy at the centre.
            </p>

            <div className="mt-9 flex flex-col gap-3 sm:flex-row">
              <Link to={checkResumePath} className="no-underline">
                <Button variant="primary" size="lg">
                  Check my resume <ArrowIcon />
                </Button>
              </Link>

              <Link to="/jobs" className="no-underline">
                <Button variant="secondary" size="lg">
                  Explore opportunities
                </Button>
              </Link>
            </div>

            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3 text-xs font-medium text-slate-500">
              <span className="flex items-center gap-2">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                  <CheckIcon />
                </span>
                Privacy-conscious analysis
              </span>
              <span className="flex items-center gap-2">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                  <CheckIcon />
                </span>
                Human-led decisions
              </span>
            </div>
          </div>

          {/* Decorative product preview */}
          <div className="relative mx-auto w-full max-w-lg">
            <div className="absolute -inset-5 rounded-[2rem] bg-gradient-to-br from-blue-200/50 to-indigo-200/40 blur-2xl" />

            <div className="relative rounded-3xl border border-white bg-white p-5 shadow-[0_25px_80px_rgba(30,64,175,0.16)] sm:p-7">
              <div className="flex items-center justify-between border-b border-slate-100 pb-5">
                <div>
                  <p className="text-sm font-bold text-slate-900">Resume analysis</p>
                  <p className="mt-1 text-xs text-slate-400">Illustrative product preview</p>
                </div>
                <span className="rounded-full bg-emerald-50 px-3 py-1 text-[10px] font-bold text-emerald-700">
                  ADVISORY
                </span>
              </div>

              <div className="mt-6 flex items-center gap-4 rounded-2xl bg-blue-50/70 p-4">
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-6 w-6">
                    <path d="M7 3h7l5 5v13H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" />
                    <path d="M14 3v6h5M9 14h6M9 18h4" />
                  </svg>
                </div>
                <div>
                  <p className="text-sm font-bold text-slate-800">Resume document</p>
                  <p className="mt-1 text-xs text-slate-500">Document review preview</p>
                </div>
                <span className="ml-auto text-xs font-semibold text-emerald-600">Ready</span>
              </div>

              <div className="mt-6 space-y-5">
                <div>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="font-semibold text-slate-700">Skills alignment</span>
                    <span className="text-slate-400">Example</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full w-[78%] rounded-full bg-gradient-to-r from-blue-600 to-indigo-500" />
                  </div>
                </div>

                <div>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="font-semibold text-slate-700">Experience evidence</span>
                    <span className="text-slate-400">Example</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full w-[65%] rounded-full bg-gradient-to-r from-indigo-500 to-violet-400" />
                  </div>
                </div>

                <div>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="font-semibold text-slate-700">Document clarity</span>
                    <span className="text-slate-400">Example</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full w-[90%] rounded-full bg-gradient-to-r from-cyan-500 to-blue-500" />
                  </div>
                </div>
              </div>

              <div className="mt-7 rounded-2xl border border-emerald-100 bg-emerald-50/70 p-4">
                <div className="flex items-center gap-2">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                    <CheckIcon />
                  </span>
                  <p className="text-xs font-bold text-emerald-800">Privacy comes first</p>
                </div>
                <p className="mt-2 text-xs leading-5 text-emerald-800/80">
                  Personal identifiers are masked before scoring.
                  Results support human review.
                </p>
              </div>

              <p className="mt-5 text-center text-[10px] text-slate-400">
                Illustrative interface — not live candidate data
              </p>
            </div>

            <div className="absolute -bottom-5 -left-5 hidden rounded-2xl border border-blue-100 bg-white px-4 py-3 shadow-xl sm:block">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Designed for
              </p>
              <p className="mt-1 text-sm font-bold text-blue-700">
                Fairer human review
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* TRUST STRIP */}
      <section className="grid gap-4 sm:grid-cols-3">
        {[
          {
            title: 'Privacy-conscious',
            description: 'Personal identifiers are masked before scoring.',
          },
          {
            title: 'Transparent insights',
            description: 'See evidence, strengths and missing requirements.',
          },
          {
            title: 'Human-led hiring',
            description: 'Scores are advisory, never automatic rejection decisions.',
          },
        ].map((item, index) => (
          <div
            key={item.title}
            className="rounded-2xl border border-slate-200/80 bg-white p-5 transition-all duration-300 hover:-translate-y-1 hover:border-blue-200 hover:shadow-lg hover:shadow-blue-900/5"
          >
            <div className="mb-4 flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-sm font-bold text-blue-700">
              0{index + 1}
            </div>
            <h3 className="text-sm font-bold text-slate-900">{item.title}</h3>
            <p className="mt-2 text-sm leading-6 text-slate-500">{item.description}</p>
          </div>
        ))}
      </section>

      {/* HUMAN DECISION POLICY */}
      <section
        aria-label="Human decision policy"
        className="relative overflow-hidden rounded-3xl border border-blue-100 bg-gradient-to-r from-blue-50 to-indigo-50 px-6 py-8 sm:px-10"
      >
        <div className="flex flex-col items-start gap-5 sm:flex-row sm:items-center">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-white text-blue-700 shadow-sm">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-6 w-6">
              <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" />
              <path d="m9 12 2 2 4-4" />
            </svg>
          </div>
          <div>
            <h2 className="font-heading text-lg font-bold text-slate-900">
              Technology supports decisions. People make them.
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Automated scores and flags are advisory only. A human makes
              every hiring decision, and candidates are never auto-rejected
              based on a score.
            </p>
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section aria-labelledby="how-it-works-heading" className="space-y-10">
        <div className="mx-auto max-w-2xl text-center">
          <Badge variant="info">Simple process</Badge>
          <h2 id="how-it-works-heading" className="mt-4 font-heading text-3xl font-extrabold tracking-tight text-slate-950 sm:text-4xl">
            From resume to clarity.
          </h2>
          <p className="mt-3 text-sm leading-7 text-slate-500 sm:text-base">
            Three transparent steps to understand your alignment with a job.
          </p>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          {HOW_IT_WORKS.map((item, index) => (
            <div
              key={item.step}
              className="group relative rounded-3xl border border-slate-200/80 bg-white p-7 transition-all duration-300 hover:-translate-y-2 hover:border-blue-200 hover:shadow-[0_20px_45px_rgba(37,99,235,0.09)]"
            >
              <div className="flex items-center justify-between">
                <span className="text-4xl font-extrabold tracking-tight text-blue-100 transition-colors group-hover:text-blue-200">
                  {item.step}
                </span>
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-sm font-bold text-blue-700">
                  {index + 1}
                </span>
              </div>
              <h3 className="mt-8 font-heading text-lg font-bold text-slate-900">
                {item.title}
              </h3>
              <p className="mt-3 text-sm leading-7 text-slate-500">
                {item.description}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* WHAT WE CHECK */}
      <section aria-labelledby="what-we-check-heading" className="space-y-10">
        <div className="mx-auto max-w-2xl text-center">
          <Badge variant="info">Detailed analysis</Badge>
          <h2 id="what-we-check-heading" className="mt-4 font-heading text-3xl font-extrabold tracking-tight text-slate-950 sm:text-4xl">
            More than just keywords.
          </h2>
          <p className="mt-3 text-sm leading-7 text-slate-500 sm:text-base">
            Four meaningful signals that help reveal the strengths and gaps in a resume.
          </p>
        </div>

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {WHAT_WE_CHECK.map((item, index) => (
            <div
              key={item.title}
              className="group rounded-3xl border border-slate-200/80 bg-white p-6 transition-all duration-300 hover:-translate-y-1.5 hover:border-blue-200 hover:shadow-xl hover:shadow-blue-900/5"
            >
              <div className="flex items-start justify-between">
                <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-700 transition-colors group-hover:bg-blue-600 group-hover:text-white">
                  <span className="h-6 w-6">
                    {FEATURE_ICONS[FEATURE_KEYS[index]]}
                  </span>
                </span>
                <span className="text-xs font-bold text-slate-300">
                  {item.number}
                </span>
              </div>

              <div className="mt-6">
                <Badge variant="neutral">{item.badge}</Badge>
                <h3 className="mt-3 font-heading text-base font-bold text-slate-900">
                  {item.title}
                </h3>
                <p className="mt-2 text-sm leading-6 text-slate-500">
                  {item.description}
                </p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* FAQ */}
      <section aria-labelledby="faq-heading" className="rounded-3xl border border-slate-200/80 bg-white px-5 py-12 shadow-sm sm:px-10 sm:py-16">
        <div className="mx-auto max-w-2xl">
          <div className="mb-9 text-center">
            <Badge variant="info">Have questions?</Badge>
            <h2 id="faq-heading" className="mt-4 font-heading text-3xl font-extrabold tracking-tight text-slate-950">
              Frequently asked questions
            </h2>
            <p className="mt-3 text-sm leading-6 text-slate-500">
              Everything you need to know about privacy, analysis and hiring decisions.
            </p>
          </div>

          <div className="space-y-3">
            {FAQS.map((faq) => (
              <Accordion key={faq.question} title={faq.question}>
                <p className="text-sm leading-7 text-slate-600">{faq.answer}</p>
              </Accordion>
            ))}
          </div>
        </div>
      </section>

      {/* FINAL CTA */}
      <section className="relative isolate overflow-hidden rounded-[2rem] bg-gradient-to-br from-blue-700 via-blue-800 to-indigo-900 px-6 py-14 text-center shadow-xl shadow-blue-900/15 sm:px-12 sm:py-16">
        <div className="pointer-events-none absolute -right-20 -top-28 -z-10 h-80 w-80 rounded-full bg-blue-400/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-40 -left-20 -z-10 h-80 w-80 rounded-full bg-indigo-300/20 blur-3xl" />

        <p className="text-xs font-bold uppercase tracking-[0.2em] text-blue-200">
          Take the next step
        </p>
        <h2 className="mx-auto mt-4 max-w-2xl font-heading text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
          Make your next application a more informed one.
        </h2>
        <p className="mx-auto mt-4 max-w-xl text-sm leading-7 text-blue-100/80 sm:text-base">
          Understand your resume, discover improvement opportunities and approach your next application with clarity.
        </p>

        <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
          <Link to={checkResumePath} className="no-underline">
            <Button variant="secondary" size="lg">
              Check my resume <ArrowIcon />
            </Button>
          </Link>
          <Link to="/jobs" className="no-underline">
            <Button variant="ghost" size="lg" className="!border !border-white/30 !text-white hover:!bg-white/10">
              Browse open jobs
            </Button>
          </Link>
        </div>
      </section>
    </div>
  )
}
