import { BookOpen, Bot, HelpCircle, KeyRound, Volume2 } from 'lucide-react';

export function HelpView() {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Help & Support</h1>
        <p className="mt-1 text-sm text-slate-600">
          Beginner guide to running AccessLearn locally and understanding how the seven AI agents work together.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-2.5">
          <div className="flex items-center gap-2 text-indigo-700">
            <KeyRound className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900">1. Setting Up Your Gemini Key</h2>
          </div>
          <p className="text-sm leading-relaxed text-slate-600">
            AccessLearn uses Google Gemini on the Python FastAPI backend. Create an API key in Google AI Studio, then paste it in the <strong>Settings</strong> tab or place it inside{' '}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">backend/.env</code> as{' '}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">GEMINI_API_KEY=your_key</code>.
          </p>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-2.5">
          <div className="flex items-center gap-2 text-purple-700">
            <BookOpen className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900">2. Supported Course Files</h2>
          </div>
          <p className="text-sm leading-relaxed text-slate-600">
            Upload text-based <strong>PDF (.pdf)</strong>, <strong>PowerPoint (.pptx)</strong>, or{' '}
            <strong>Word (.docx)</strong> files up to 25 MB. Scanned PDFs that contain only flat page images without embedded text should be OCR-processed first for best results.
          </p>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-2.5">
          <div className="flex items-center gap-2 text-blue-700">
            <Bot className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900">3. How the 7 Agents Cooperate</h2>
          </div>
          <ul className="list-disc space-y-1 pl-5 text-xs leading-relaxed text-slate-600">
            <li><strong>Supervisor Agent:</strong> Validates files and coordinates every stage.</li>
            <li><strong>Document Reader Agent:</strong> Extracts text, pages/slides, and images.</li>
            <li><strong>Summary Agent:</strong> Writes structured academic summaries.</li>
            <li><strong>Simplification Agent:</strong> Rewrites content in easy English + glossary.</li>
            <li><strong>Accessibility Agent:</strong> Creates dyslexia-friendly layouts & image alt text.</li>
            <li><strong>Audio Agent:</strong> Creates narration scripts and MP3/WAV audio.</li>
            <li><strong>Verification Agent:</strong> Audits outputs for completeness and quality.</li>
          </ul>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-2.5">
          <div className="flex items-center gap-2 text-emerald-700">
            <Volume2 className="h-5 w-5" aria-hidden="true" />
            <h2 className="text-base font-semibold text-slate-900">4. Audio & Offline Fallback</h2>
          </div>
          <p className="text-sm leading-relaxed text-slate-600">
            The Audio Agent generates a playable MP3 using <code className="rounded bg-slate-100 px-1 text-xs">gTTS</code> when internet access is available, and automatically falls back to Windows offline speech synthesis (<code className="rounded bg-slate-100 px-1 text-xs">pyttsx3</code> WAV) if offline.
          </p>
        </section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-2.5">
        <div className="flex items-center gap-2 text-indigo-700">
          <HelpCircle className="h-5 w-5" aria-hidden="true" />
          <h2 className="text-base font-semibold text-slate-900">PostgreSQL Database Setup (Required)</h2>
        </div>
        <p className="text-sm leading-relaxed text-slate-600">
          AccessLearn stores documents, seven-agent execution logs, generated results, and verification approvals in PostgreSQL:
        </p>
        <ol className="list-decimal space-y-1.5 pl-5 text-xs leading-relaxed text-slate-600">
          <li>
            <strong>Option A (Local PostgreSQL 18):</strong> Create a database named{' '}
            <code className="rounded bg-slate-100 px-1">accesslearn</code> using pgAdmin or{' '}
            <code className="rounded bg-slate-100 px-1">psql -U postgres -c "CREATE DATABASE accesslearn;"</code>.
          </li>
          <li>
            <strong>Option B (Docker):</strong> Run{' '}
            <code className="rounded bg-slate-100 px-1">docker compose up -d</code> in the project root folder.
          </li>
          <li>
            Update <code className="rounded bg-slate-100 px-1">DATABASE_URL</code> inside{' '}
            <code className="rounded bg-slate-100 px-1">backend/.env</code>, then run{' '}
            <code className="rounded bg-slate-100 px-1">.\.venv\Scripts\python.exe init_db.py</code> inside{' '}
            <code className="rounded bg-slate-100 px-1">backend</code>.
          </li>
        </ol>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center gap-2 text-slate-900">
          <HelpCircle className="h-5 w-5 text-indigo-600" aria-hidden="true" />
          <h2 className="text-base font-semibold">Troubleshooting Tips</h2>
        </div>
        <div className="mt-3 space-y-2 text-sm text-slate-600">
          <p>
            <strong>Backend unreachable:</strong> Start the Python server inside{' '}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">backend</code> with{' '}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
              .venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
            </code>.
          </p>
          <p>
            <strong>Need to edit AI output?</strong> Open <strong>Results</strong>, click{' '}
            <strong>Edit Results</strong>, make adjustments for your students, and click{' '}
            <strong>Save Changes</strong> before downloading.
          </p>
        </div>
      </section>
    </div>
  );
}
