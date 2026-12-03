import { useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import client from '../api/api';
import { errorMessage } from '../trading/shared';
import type {
  LearningProgress,
  Lesson,
  LessonsResponse,
  QuizAnswers,
  QuizQuestion,
  QuizResult,
  QuizzesResponse,
} from './types';
import './analytics.css';

export default function LearningHub() {
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [progress, setProgress] = useState<LearningProgress | null>(null);
  const [quizzesByLesson, setQuizzesByLesson] = useState<Record<string, QuizQuestion[]>>({});
  const [selectedLessonId, setSelectedLessonId] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [answers, setAnswers] = useState<QuizAnswers>({});
  const [quizResult, setQuizResult] = useState<QuizResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function loadLearningData() {
      setLoading(true);
      setError('');
      try {
        const [lessonsRes, progressRes, quizzesRes] = await Promise.all([
          client.get<LessonsResponse>('/learning/lessons'),
          client.get<LearningProgress>('/learning/progress'),
          client.get<QuizzesResponse>('/learning/quizzes'),
        ]);
        if (!active) return;

        const fetchedLessons = lessonsRes.data.lessons;
        setLessons(fetchedLessons);
        setProgress(progressRes.data);

        const qMap: Record<string, QuizQuestion[]> = {};
        for (const item of quizzesRes.data.quizzes) {
          qMap[item.lesson_id] = item.questions;
        }
        setQuizzesByLesson(qMap);

        if (fetchedLessons.length > 0) {
          setSelectedLessonId(fetchedLessons[0].id);
        }
      } catch (err: unknown) {
        if (active) setError(errorMessage(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadLearningData();
    return () => {
      active = false;
    };
  }, []);

  const categories = useMemo(() => {
    const set = new Set(lessons.map((l) => l.category));
    return ['All', ...Array.from(set)];
  }, [lessons]);

  const filteredLessons = useMemo(() => {
    if (selectedCategory === 'All') return lessons;
    return lessons.filter((l) => l.category === selectedCategory);
  }, [lessons, selectedCategory]);

  const activeLesson = useMemo(
    () => filteredLessons.find((l) => l.id === selectedLessonId) || filteredLessons[0] || null,
    [filteredLessons, selectedLessonId],
  );

  const completedSet = useMemo(
    () => new Set(progress?.completed_lessons ?? []),
    [progress?.completed_lessons],
  );

  const activeQuestions = activeLesson ? quizzesByLesson[activeLesson.id] || [] : [];

  function handleSelectLesson(id: string) {
    setSelectedLessonId(id);
    setAnswers({});
    setQuizResult(null);
  }

  function handleSelectCategory(category: string) {
    setSelectedCategory(category);
    const nextLessons = category === 'All'
      ? lessons
      : lessons.filter((lesson) => lesson.category === category);
    setSelectedLessonId(nextLessons[0]?.id ?? null);
    setAnswers({});
    setQuizResult(null);
  }

  async function handleToggleComplete(lessonId: string, completed: boolean) {
    setSubmitting(true);
    setError('');
    try {
      const res = await client.post<LearningProgress>('/learning/progress', {
        lesson_id: lessonId,
        completed,
      });
      setProgress(res.data);
    } catch (err: unknown) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmitQuiz(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!activeLesson) return;
    setSubmitting(true);
    setError('');
    try {
      const res = await client.post<QuizResult>('/learning/quizzes/submit', {
        lesson_id: activeLesson.id,
        answers,
      });
      setQuizResult(res.data);
      const progressRes = await client.get<LearningProgress>('/learning/progress');
      setProgress(progressRes.data);
    } catch (err: unknown) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return <div className="analytics-page"><p>Loading Financial Learning Hub...</p></div>;
  }
  if (!progress) {
    return (
      <div className="analytics-page">
        <h1>Financial Learning Hub</h1>
        <div className="analytics-error" role="alert">{error || 'Learning data is unavailable.'}</div>
      </div>
    );
  }

  const latestAttempt = activeLesson
    ? progress.quiz_attempts.find((attempt) => attempt.lesson_id === activeLesson.id)
    : undefined;

  return (
    <div className="analytics-page">
      <div className="analytics-header">
        <div>
          <h1>Financial Learning Hub</h1>
          <p className="analytics-subtitle">
            Build core stock market foundations, test your knowledge with quizzes, and track completion progress.
          </p>
        </div>
        <span className="analytics-badge">
          {progress.completed_count} / {progress.total_lessons} Completed ({progress.completion_percentage}%)
        </span>
      </div>

      {error && <div className="analytics-error" role="alert">{error}</div>}

      <div className="analytics-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <strong>Overall Course Progress</strong>
          <span>{progress.completion_percentage}%</span>
        </div>
        <div className="analytics-bar-track">
          <div
            className="analytics-bar-fill analytics-bar-fill--gain"
            style={{ width: `${progress.completion_percentage}%` }}
          />
        </div>
        <div className="analytics-form-row" style={{ marginTop: '0.75rem', marginBottom: 0 }}>
          <div className="analytics-field">
            <label htmlFor="lesson-category-filter">Filter by Topic Category</label>
            <select
              id="lesson-category-filter"
              value={selectedCategory}
              disabled={submitting}
              onChange={(e) => handleSelectCategory(e.target.value)}
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="learning-layout">
        <aside className="analytics-card" aria-label="Lesson list">
          <h2>Lessons ({filteredLessons.length})</h2>
          <div className="learning-list">
            {filteredLessons.map((lesson) => {
              const isDone = completedSet.has(lesson.id);
              const isSelected = activeLesson?.id === lesson.id;
              return (
                <button
                  key={lesson.id}
                  type="button"
                  className={`learning-item ${isSelected ? 'learning-item--active' : ''}`}
                  onClick={() => handleSelectLesson(lesson.id)}
                  disabled={submitting}
                  aria-current={isSelected ? 'true' : undefined}
                >
                  <div>
                    <div style={{ fontWeight: 600 }}>
                      {lesson.order}. {lesson.title}
                    </div>
                    <div className="analytics-muted" style={{ fontSize: '0.8rem' }}>
                      {lesson.category} · {lesson.estimated_minutes} min
                    </div>
                  </div>
                  {isDone && <span className="analytics-badge analytics-badge--good">Done</span>}
                </button>
              );
            })}
          </div>
        </aside>

        <section>
          {activeLesson ? (
            <>
              <article className="analytics-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <div>
                    <span className="analytics-badge">{activeLesson.category}</span>
                    <h2 style={{ fontSize: '1.35rem', marginTop: '0.5rem' }}>
                      Lesson {activeLesson.order}: {activeLesson.title}
                    </h2>
                  </div>
                  <button
                    type="button"
                    className={`analytics-btn ${completedSet.has(activeLesson.id) ? 'analytics-btn--secondary' : ''}`}
                    disabled={submitting}
                    onClick={() =>
                      handleToggleComplete(activeLesson.id, !completedSet.has(activeLesson.id))
                    }
                  >
                    {completedSet.has(activeLesson.id) ? 'Completed ✓ (Undo)' : 'Mark Lesson Complete'}
                  </button>
                </div>

                <p className="analytics-muted" style={{ marginTop: '0.5rem' }}>
                  {activeLesson.summary}
                </p>

                <p style={{ marginTop: '1rem', lineHeight: 1.65 }}>
                  {activeLesson.content}
                </p>

                <div className="learning-takeaway">
                  <strong>Key Takeaway:</strong> {activeLesson.key_takeaway}
                </div>
              </article>

              <article className="analytics-card">
                <h2>Quick Knowledge Check</h2>
                {latestAttempt && (
                  <p className="analytics-muted" style={{ marginBottom: '0.75rem' }}>
                    Last saved attempt: {latestAttempt.score} / {latestAttempt.total_questions}
                    {' · '}{new Date(latestAttempt.submitted_at).toLocaleString()}
                  </p>
                )}
                {activeQuestions.length === 0 ? (
                  <p className="analytics-muted">No quiz questions available for this lesson yet.</p>
                ) : (
                  <form onSubmit={handleSubmitQuiz}>
                    {activeQuestions.map((q, idx) => (
                      <div key={q.id} style={{ marginBottom: '1rem' }}>
                        <p style={{ fontWeight: 600, marginBottom: '0.45rem' }}>
                          {idx + 1}. {q.question}
                        </p>
                        {q.options.map((opt, optIdx) => (
                          <label key={optIdx} className="learning-quiz-option">
                            <input
                              type="radio"
                              name={q.id}
                              required
                              disabled={submitting}
                              checked={answers[q.id] === optIdx}
                              onChange={() =>
                                setAnswers((prev) => ({ ...prev, [q.id]: optIdx }))
                              }
                            />
                            <span>{opt}</span>
                          </label>
                        ))}
                      </div>
                    ))}

                    <button
                      type="submit"
                      className="analytics-btn"
                      disabled={
                        submitting ||
                        activeQuestions.some((q) => answers[q.id] === undefined)
                      }
                    >
                      {submitting ? 'Grading...' : 'Submit Quiz'}
                    </button>
                  </form>
                )}

                {quizResult && quizResult.lesson_id === activeLesson.id && (
                  <div style={{ marginTop: '1rem' }}>
                    <div className="learning-takeaway">
                      <strong>
                        Score: {quizResult.score} / {quizResult.total_questions} ({quizResult.score_percentage}%)
                      </strong>{' '}
                      — {quizResult.passed ? 'Passed! Lesson marked complete.' : 'Review the explanations below and try again.'}
                    </div>
                    {quizResult.results.map((r) => (
                      <div
                        key={r.question_id}
                        className={`analytics-alert ${r.is_correct ? '' : 'analytics-alert--high'}`}
                      >
                        <div className="analytics-alert-title">
                          {r.is_correct ? 'Correct ✓' : 'Incorrect ✕'}
                        </div>
                        <p>{r.explanation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </article>
            </>
          ) : (
            <div className="analytics-card">
              <p className="analytics-muted">Select a lesson on the left to start learning.</p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}