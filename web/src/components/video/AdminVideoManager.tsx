import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Eye,
  Plus,
  RefreshCw,
  Search,
  Star,
  Trash2,
  AlertTriangle,
  Pencil,
  Globe,
  EyeOff,
  KeyRound,
  Link2,
} from 'lucide-react';
import { apiRequest, formatDateTime } from '../../lib/api';
import { EducationalVideoItem, VideoCategory, YouTubeSearchCandidate } from '../../types';
import {
  AlertBox,
  EmptyState,
  LoadingSkeleton,
  ModalDialog,
  PageHeading,
  StatTile,
  StatusBadge,
  ToggleSwitch,
  useToast,
} from '../ui';

const QUICK_QUERIES = [
  'denture cleaning ADA dentist',
  'removable partial denture care prosthodontist',
  'eating speaking new dentures NHS',
  'denture gum care oral hygiene',
];

function extractYouTubeId(raw: string): string {
  const s = raw.trim();
  if (/^[A-Za-z0-9_-]{11}$/.test(s)) return s;
  const watchMatch = s.match(/[?&]v=([A-Za-z0-9_-]{11})/);
  if (watchMatch) return watchMatch[1];
  const shortMatch = s.match(/youtu\.be\/([A-Za-z0-9_-]{11})/);
  if (shortMatch) return shortMatch[1];
  const embedMatch = s.match(/embed\/([A-Za-z0-9_-]{11})/);
  if (embedMatch) return embedMatch[1];
  return s;
}

export const AdminVideoManager: React.FC = () => {
  const { pushToast } = useToast();
  const [statusInfo, setStatusInfo] = useState<any>(null);
  const [categories, setCategories] = useState<VideoCategory[]>([]);
  const [library, setLibrary] = useState<EducationalVideoItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ kind: 'success' | 'error' | 'info'; msg: string } | null>(null);

  // YouTube search state
  const [searchQ, setSearchQ] = useState('');
  const [maxResults, setMaxResults] = useState(8);
  const [searching, setSearching] = useState(false);
  const [searchMeta, setSearchMeta] = useState<{ cached: boolean; cached_at: string; query: string } | null>(null);
  const [results, setResults] = useState<YouTubeSearchCandidate[]>([]);

  // Direct ID / URL lookup
  const [directInput, setDirectInput] = useState('');

  // Preview / Add / Edit / Delete modals
  const [previewItem, setPreviewItem] = useState<YouTubeSearchCandidate | null>(null);
  const [addTarget, setAddTarget] = useState<YouTubeSearchCandidate | null>(null);
  const [addForm, setAddForm] = useState({
    category_id: '',
    title: '',
    description: '',
    source_credibility_note: '',
    is_featured: false,
    is_published: true,
  });
  const [editTarget, setEditTarget] = useState<EducationalVideoItem | null>(null);
  const [editForm, setEditForm] = useState({
    category_id: '',
    title: '',
    description: '',
    source_credibility_note: '',
    disclaimer: '',
    is_featured: false,
    is_published: true,
  });
  const [deleteTarget, setDeleteTarget] = useState<EducationalVideoItem | null>(null);
  const [saving, setSaving] = useState(false);

  const notify = (kind: 'success' | 'error' | 'info', msg: string) => {
    setFeedback({ kind, msg });
    pushToast(kind, msg);
  };

  const loadAll = async () => {
    setLoading(true);
    try {
      const [st, cats, list] = await Promise.all([
        apiRequest('/admin/videos/status'),
        apiRequest<VideoCategory[]>('/videos/categories'),
        apiRequest<EducationalVideoItem[]>('/admin/videos'),
      ]);
      setStatusInfo(st);
      setCategories(cats);
      setLibrary(list);
      if (cats.length > 0 && !addForm.category_id) {
        setAddForm((f) => ({ ...f, category_id: cats[0].id }));
      }
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const runSearch = async (queryOverride?: string, refresh = false) => {
    const q = (queryOverride ?? searchQ).trim();
    if (q.length < 2) {
      notify('error', 'Enter at least 2 characters to search YouTube.');
      return;
    }
    setSearchQ(q);
    setSearching(true);
    setFeedback(null);
    try {
      const res = await apiRequest<{
        query: string;
        cached: boolean;
        cached_at: string;
        items: YouTubeSearchCandidate[];
      }>(`/admin/videos/youtube-search?q=${encodeURIComponent(q)}&max_results=${maxResults}&refresh=${refresh}`);
      setResults(res.items);
      setSearchMeta({ cached: res.cached, cached_at: res.cached_at, query: res.query });
      notify(
        'info',
        res.cached
          ? `Loaded ${res.items.length} cached results (0 YouTube quota units spent).`
          : `Fetched ${res.items.length} fresh YouTube videos and cached them.`,
      );
      setStatusInfo(await apiRequest('/admin/videos/status'));
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setSearching(false);
    }
  };

  const handleDirectPreview = async (e: React.FormEvent) => {
    e.preventDefault();
    const ytId = extractYouTubeId(directInput);
    if (!/^[A-Za-z0-9_-]{11}$/.test(ytId)) {
      notify('error', 'Enter a valid YouTube video URL or 11-character video ID.');
      return;
    }
    try {
      const meta = await apiRequest<YouTubeSearchCandidate>(`/admin/videos/youtube-preview/${ytId}`);
      setPreviewItem(meta);
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const openAddModal = (item: YouTubeSearchCandidate) => {
    setAddTarget(item);
    setAddForm({
      category_id: categories[0]?.id || '',
      title: item.title,
      description: item.description,
      source_credibility_note: item.appears_reputable_source ? 'Appears institutional — confirm channel before publishing' : '',
      is_featured: false,
      is_published: true,
    });
  };

  const submitAddVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!addTarget || saving) return;
    setSaving(true);
    try {
      await apiRequest('/admin/videos', {
        method: 'POST',
        body: JSON.stringify({
          youtube_video_id: addTarget.youtube_video_id,
          category_id: addForm.category_id,
          title: addForm.title.trim(),
          description: addForm.description,
          source_credibility_note: addForm.source_credibility_note.trim() || undefined,
          is_featured: addForm.is_featured,
          is_published: addForm.is_published,
        }),
      });
      setAddTarget(null);
      setResults((prev) =>
        prev.map((r) => (r.youtube_video_id === addTarget.youtube_video_id ? { ...r, already_in_library: true } : r)),
      );
      notify('success', 'Video added to the Video Learning Hub library.');
      await loadAll();
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setSaving(false);
    }
  };

  const openEditModal = (v: EducationalVideoItem) => {
    setEditTarget(v);
    setEditForm({
      category_id: v.category_id,
      title: v.title,
      description: v.description,
      source_credibility_note: v.source_credibility_note || '',
      disclaimer: v.disclaimer,
      is_featured: v.is_featured,
      is_published: v.is_published,
    });
  };

  const submitEditVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget || saving) return;
    setSaving(true);
    try {
      await apiRequest(`/admin/videos/${editTarget.id}`, {
        method: 'PUT',
        body: JSON.stringify(editForm),
      });
      setEditTarget(null);
      notify('success', 'Video details updated.');
      await loadAll();
    } catch (err: any) {
      notify('error', err.message);
    } finally {
      setSaving(false);
    }
  };

  const quickUpdate = async (
    v: EducationalVideoItem,
    patch: Partial<{ is_published: boolean; is_featured: boolean; refresh_metadata: boolean }>,
    msg: string,
  ) => {
    try {
      await apiRequest(`/admin/videos/${v.id}`, {
        method: 'PUT',
        body: JSON.stringify(patch),
      });
      notify('success', msg);
      await loadAll();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiRequest(`/admin/videos/${deleteTarget.id}`, { method: 'DELETE' });
      setDeleteTarget(null);
      notify('success', 'Video removed from the library.');
      await loadAll();
    } catch (err: any) {
      notify('error', err.message);
    }
  };

  if (loading) return <LoadingSkeleton variant="dashboard" />;

  return (
    <div className="space-y-6 d360-view-enter">
      <PageHeading
        title="Video Learning Hub Management"
        description="Search YouTube via the backend API, vet reputable dental sources, and publish approved videos to Patients, Doctors, and Caregivers."
        badge={
          <StatusBadge
            status={statusInfo?.api_key_configured ? 'verified' : 'pending'}
            label={statusInfo?.api_key_configured ? 'YouTube API Connected' : 'YOUTUBE_API_KEY Missing'}
            dot
          />
        }
      />

      {!statusInfo?.api_key_configured && (
        <div className="rounded-2xl border border-[#EBD8B4] bg-[#FBF6EC] p-5 flex items-start gap-3 text-sm text-[#6A4811]">
          <KeyRound className="w-5 h-5 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <strong className="font-bold text-[#5A3B09] block">YOUTUBE_API_KEY is not configured on the backend</strong>
            <p className="text-xs leading-relaxed">
              Add <code className="font-mono bg-white/80 px-1.5 py-0.5 rounded">YOUTUBE_API_KEY</code> in{' '}
              <strong>Render → Environment Variables</strong> (or local gitignored{' '}
              <code className="font-mono bg-white/80 px-1.5 py-0.5 rounded">backend/.env</code>) and restart the API.
              Never place the key in frontend code or commit it to GitHub. Already-approved videos remain browsable from PostgreSQL.
            </p>
          </div>
        </div>
      )}

      {feedback && (
        <AlertBox kind={feedback.kind} onDismiss={() => setFeedback(null)}>{feedback.msg}</AlertBox>
      )}

      {/* Compact Metrics Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile label="Library Videos" value={statusInfo?.total_videos ?? 0} detail="Total curated records" icon={<Eye className="w-5 h-5" />} />
        <StatTile label="Published" value={statusInfo?.published_videos ?? 0} detail="Visible in Learning Hub" tone="mint" icon={<Globe className="w-5 h-5" />} />
        <StatTile label="Featured" value={statusInfo?.featured_videos ?? 0} detail="Shown in Hero & spotlight" tone="cream" icon={<Star className="w-5 h-5" />} />
        <StatTile
          label="Searches Today"
          value={`${statusInfo?.searches_cached_today ?? 0}/${statusInfo?.daily_search_limit ?? 60}`}
          detail={`Cache TTL ${Math.round((statusInfo?.cache_ttl_seconds ?? 3600) / 60)}m`}
          icon={<Search className="w-5 h-5" />}
        />
      </div>

      {/* YouTube Discovery & Direct Lookup */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-8 d360-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-base font-bold text-charcoal">Search YouTube (Backend Cached)</h2>
              <p className="text-xs text-muted-grey mt-0.5">
                Prioritize reputable dental associations, universities, hospitals, and verified prosthodontists.
              </p>
            </div>
            {searchMeta && (
              <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-light-mint border border-mint-border text-deep-teal">
                {searchMeta.cached ? 'Served from DB Cache' : 'Fresh API Result'}
              </span>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              runSearch(searchQ, false);
            }}
            className="flex flex-col sm:flex-row gap-2.5"
          >
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-subtle-grey absolute left-3.5 top-3.5" />
              <input
                type="search"
                placeholder="e.g. ADA how to clean dentures properly"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                className="d360-input h-11 pl-10"
              />
            </div>
            <select
              aria-label="Maximum search results"
              value={maxResults}
              onChange={(e) => setMaxResults(Number(e.target.value))}
              className="d360-input h-11 sm:w-28"
            >
              <option value={6}>6 results</option>
              <option value={8}>8 results</option>
              <option value={12}>12 results</option>
              <option value={15}>15 results</option>
            </select>
            <button type="submit" disabled={searching} className="d360-btn-primary px-5 h-11 text-sm shrink-0">
              {searching ? 'Searching…' : 'Search YouTube'}
            </button>
            {searchMeta && (
              <button
                type="button"
                disabled={searching}
                onClick={() => runSearch(searchMeta.query, true)}
                title="Bypass cache and spend YouTube quota"
                className="d360-btn-secondary px-3.5 h-11 text-xs shrink-0"
              >
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            )}
          </form>

          <div className="flex flex-wrap gap-1.5">
            {QUICK_QUERIES.map((qq) => (
              <button
                key={qq}
                type="button"
                onClick={() => runSearch(qq, false)}
                className="px-2.5 py-1 rounded-full bg-soft-cream border border-warm-border hover:border-deep-teal text-[11px] font-medium text-charcoal transition"
              >
                {qq}
              </button>
            ))}
          </div>
        </div>

        {/* Low-quota Direct URL / ID Preview */}
        <form onSubmit={handleDirectPreview} className="lg:col-span-4 d360-card-cream p-6 space-y-3">
          <div className="flex items-center gap-2 font-display text-sm font-bold text-charcoal">
            <Link2 className="w-4 h-4 text-deep-teal" />
            Add by YouTube URL or ID
          </div>
          <p className="text-xs text-muted-grey leading-relaxed">
            Uses only <strong>1 quota unit</strong> (vs. 100 units for search). Paste a trusted dental video URL or 11-character ID.
          </p>
          <input
            required
            placeholder="https://youtube.com/watch?v=... or ID"
            value={directInput}
            onChange={(e) => setDirectInput(e.target.value)}
            className="d360-input h-11 text-xs font-mono"
          />
          <button type="submit" className="d360-btn-mint w-full h-10 text-xs">
            Fetch & Preview Metadata
          </button>
        </form>
      </div>

      {/* Search Results Grid */}
      {results.length > 0 && (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-base font-bold text-charcoal">
              Search Results — Review Before Adding
            </h2>
            <button type="button" onClick={() => setResults([])} className="text-xs font-semibold text-muted-grey hover:text-charcoal">
              Clear results
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {results.map((item) => (
              <div key={item.youtube_video_id} className="d360-card overflow-hidden flex flex-col">
                <div className="relative aspect-video bg-soft-cream">
                  <img src={item.thumbnail_url} alt={item.title} className="w-full h-full object-cover" loading="lazy" />
                  <span className="absolute bottom-2 right-2 px-2 py-0.5 rounded bg-dark-forest/90 text-white text-[10px] font-bold tabular-nums">
                    {item.duration_label}
                  </span>
                </div>
                <div className="p-4 flex-1 flex flex-col justify-between gap-3">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap gap-1.5">
                      <StatusBadge
                        status={item.is_embeddable ? 'approved' : 'pending'}
                        label={item.is_embeddable ? 'Embeddable' : item.availability_status}
                      />
                      {item.appears_reputable_source && (
                        <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-soft-cream border border-warm-border text-charcoal">
                          Dental keyword match
                        </span>
                      )}
                    </div>
                    <h3 className="font-display text-sm font-bold text-charcoal leading-snug line-clamp-2">{item.title}</h3>
                    <p className="text-xs text-muted-grey truncate">{item.channel_name}</p>
                  </div>
                  <div className="flex gap-2">
                    <button type="button" onClick={() => setPreviewItem(item)} className="d360-btn-secondary flex-1 py-2 text-xs">
                      <Eye className="w-3.5 h-3.5" /> Preview
                    </button>
                    {item.already_in_library ? (
                      <span className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-light-mint border border-mint-border text-deep-teal text-xs font-bold flex-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> In Library
                      </span>
                    ) : (
                      <button type="button" onClick={() => openAddModal(item)} className="d360-btn-primary flex-1 py-2 text-xs">
                        <Plus className="w-3.5 h-3.5" /> Add
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Curated Library Table */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-base font-bold text-charcoal">Approved & Draft Video Library</h2>
          <button type="button" onClick={loadAll} className="inline-flex items-center gap-1 text-xs font-semibold text-deep-teal hover:underline">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>

        {library.length === 0 ? (
          <EmptyState
            icon={<Search className="w-5 h-5" />}
            title="No videos in the library yet"
            description="Search YouTube above or paste a trusted dental video URL to preview, categorize, and approve your first educational video."
          />
        ) : (
          <div tabIndex={0} role="region" aria-label="Video library management table" className="dcc-table-region">
            <table className="dcc-table">
              <thead>
                <tr>
                  <th scope="col">Video</th>
                  <th scope="col">Category</th>
                  <th scope="col">Duration</th>
                  <th scope="col">Status</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {library.map((v) => (
                  <tr key={v.id}>
                    <td>
                      <div className="flex items-center gap-3 min-w-[220px]">
                        <img src={v.thumbnail_url} alt={v.title} className="w-20 aspect-video rounded-lg object-cover bg-soft-cream shrink-0" />
                        <div className="min-w-0">
                          <div className="font-bold text-charcoal text-xs sm:text-sm line-clamp-2">{v.title}</div>
                          <div className="text-[11px] text-muted-grey truncate">{v.channel_name}</div>
                        </div>
                      </div>
                    </td>
                    <td className="text-xs font-medium">{v.category_name}</td>
                    <td className="tabular-nums text-xs whitespace-nowrap">{v.duration_label}</td>
                    <td className="space-y-1">
                      <div className="flex flex-wrap gap-1">
                        <StatusBadge status={v.is_published ? 'approved' : 'pending'} label={v.is_published ? 'Published' : 'Draft'} dot />
                        {v.is_featured && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-deep-teal text-white text-[10px] font-bold">
                            <Star className="w-2.5 h-2.5 fill-white" /> Featured
                          </span>
                        )}
                      </div>
                      {v.availability_status !== 'available' && (
                        <div className="text-[10px] font-semibold text-[#8E352A] flex items-center gap-1">
                          <AlertTriangle className="w-3 h-3" /> {v.availability_status}
                        </div>
                      )}
                      {v.metadata_refreshed_at && (
                        <div className="text-[10px] text-subtle-grey tabular-nums">
                          Checked {formatDateTime(v.metadata_refreshed_at)}
                        </div>
                      )}
                    </td>
                    <td className="whitespace-nowrap">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            quickUpdate(
                              v,
                              { is_published: !v.is_published },
                              v.is_published ? 'Video unpublished from patient view.' : 'Video published to Video Learning Hub.',
                            )
                          }
                          className="d360-btn-secondary px-2.5 py-1.5 text-[11px]"
                        >
                          {v.is_published ? <EyeOff className="w-3.5 h-3.5" /> : <Globe className="w-3.5 h-3.5" />}
                          {v.is_published ? 'Unpublish' : 'Publish'}
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            quickUpdate(
                              v,
                              { is_featured: !v.is_featured },
                              v.is_featured ? 'Removed from Featured videos.' : 'Added to Featured videos.',
                            )
                          }
                          className={v.is_featured ? 'd360-btn-mint px-2.5 py-1.5 text-[11px]' : 'd360-btn-secondary px-2.5 py-1.5 text-[11px]'}
                        >
                          <Star className={`w-3.5 h-3.5 ${v.is_featured ? 'fill-deep-teal' : ''}`} />
                        </button>
                        <button
                          type="button"
                          onClick={() => openEditModal(v)}
                          aria-label={`Edit ${v.title}`}
                          className="d360-btn-secondary px-2.5 py-1.5 text-[11px]"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            quickUpdate(v, { refresh_metadata: true }, 'Refreshed video metadata & embed status from YouTube.')
                          }
                          aria-label={`Refresh metadata for ${v.title}`}
                          className="d360-btn-secondary px-2.5 py-1.5 text-[11px]"
                        >
                          <RefreshCw className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(v)}
                          aria-label={`Delete ${v.title}`}
                          className="px-2.5 py-1.5 rounded-xl border border-[#EACDC8] bg-[#FCEEEC] text-[#8E352A] text-[11px] font-semibold hover:bg-[#f7deda]"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Preview Modal */}
      <ModalDialog open={Boolean(previewItem)} onClose={() => setPreviewItem(null)} title="Preview YouTube Video">
        {previewItem && (
          <div className="space-y-4">
            {previewItem.is_embeddable && previewItem.availability_status === 'available' ? (
              <div className="relative aspect-video rounded-xl overflow-hidden bg-black">
                <iframe
                  title={previewItem.title}
                  src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(previewItem.youtube_video_id)}?rel=0`}
                  className="absolute inset-0 w-full h-full border-0"
                  allowFullScreen
                />
              </div>
            ) : (
              <div className="rounded-xl bg-[#FBF6EC] border border-[#EBD8B4] p-4 text-xs text-[#6A4811]">
                Embedding is disabled or this video is unavailable ({previewItem.availability_status}).
              </div>
            )}
            <div>
              <h3 className="font-display font-bold text-charcoal">{previewItem.title}</h3>
              <p className="text-xs text-muted-grey mt-0.5">{previewItem.channel_name} · {previewItem.duration_label}</p>
              <p className="text-xs text-muted-grey mt-2 leading-relaxed line-clamp-5">{previewItem.description}</p>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setPreviewItem(null)} className="d360-btn-secondary px-4 py-2 text-xs">Close</button>
              <button
                type="button"
                onClick={() => {
                  const chosen = previewItem;
                  setPreviewItem(null);
                  openAddModal(chosen);
                }}
                className="d360-btn-primary px-4 py-2 text-xs"
              >
                Add to Library
              </button>
            </div>
          </div>
        )}
      </ModalDialog>

      {/* Add to Library Modal */}
      <ModalDialog open={Boolean(addTarget)} onClose={() => setAddTarget(null)} title="Add Video to Learning Hub">
        {addTarget && (
          <form onSubmit={submitAddVideo} className="space-y-4">
            <div className="flex gap-3 p-3 rounded-xl bg-soft-cream/70 border border-warm-border">
              <img src={addTarget.thumbnail_url} alt={addTarget.title} className="w-24 aspect-video rounded-lg object-cover shrink-0" />
              <div className="min-w-0">
                <p className="text-xs font-bold text-charcoal line-clamp-2">{addTarget.title}</p>
                <p className="text-[11px] text-muted-grey mt-0.5">{addTarget.channel_name} · {addTarget.duration_label}</p>
              </div>
            </div>
            <div>
              <label htmlFor="add-vid-cat" className="block text-xs font-bold mb-1">Category</label>
              <select id="add-vid-cat" required value={addForm.category_id} onChange={(e) => setAddForm({ ...addForm, category_id: e.target.value })} className="d360-input h-11">
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="add-vid-title" className="block text-xs font-bold mb-1">Display title</label>
              <input id="add-vid-title" required value={addForm.title} onChange={(e) => setAddForm({ ...addForm, title: e.target.value })} className="d360-input h-10" />
            </div>
            <div>
              <label htmlFor="add-vid-desc" className="block text-xs font-bold mb-1">Description</label>
              <textarea id="add-vid-desc" rows={3} value={addForm.description} onChange={(e) => setAddForm({ ...addForm, description: e.target.value })} className="d360-input py-2.5" />
            </div>
            <div>
              <label htmlFor="add-vid-note" className="block text-xs font-bold mb-1">Source note (optional — avoid claiming unverified medical status)</label>
              <input id="add-vid-note" placeholder="e.g. Published by American Dental Association" value={addForm.source_credibility_note} onChange={(e) => setAddForm({ ...addForm, source_credibility_note: e.target.value })} className="d360-input h-10" />
            </div>
            <div className="rounded-xl bg-warm-ivory border border-warm-border px-4 py-1">
              <ToggleSwitch checked={addForm.is_published} onChange={(v) => setAddForm({ ...addForm, is_published: v })} label="Publish immediately" description="Approve this video so Patients, Doctors, and Caregivers can watch it" />
              <ToggleSwitch checked={addForm.is_featured} onChange={(v) => setAddForm({ ...addForm, is_featured: v })} label="Feature in Hero & Spotlight" description="Highlight at the top of the Video Learning Hub" />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setAddTarget(null)} className="d360-btn-secondary px-4 py-2 text-sm">Cancel</button>
              <button type="submit" disabled={saving} className="d360-btn-primary px-5 py-2 text-sm">{saving ? 'Saving…' : 'Save Video'}</button>
            </div>
          </form>
        )}
      </ModalDialog>

      {/* Edit Video Modal */}
      <ModalDialog open={Boolean(editTarget)} onClose={() => setEditTarget(null)} title="Edit Library Video">
        {editTarget && (
          <form onSubmit={submitEditVideo} className="space-y-4">
            <div>
              <label htmlFor="ed-vid-cat" className="block text-xs font-bold mb-1">Category</label>
              <select id="ed-vid-cat" required value={editForm.category_id} onChange={(e) => setEditForm({ ...editForm, category_id: e.target.value })} className="d360-input h-11">
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="ed-vid-title" className="block text-xs font-bold mb-1">Title</label>
              <input id="ed-vid-title" required value={editForm.title} onChange={(e) => setEditForm({ ...editForm, title: e.target.value })} className="d360-input h-10" />
            </div>
            <div>
              <label htmlFor="ed-vid-desc" className="block text-xs font-bold mb-1">Description</label>
              <textarea id="ed-vid-desc" rows={3} value={editForm.description} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} className="d360-input py-2.5" />
            </div>
            <div>
              <label htmlFor="ed-vid-note" className="block text-xs font-bold mb-1">Source note</label>
              <input id="ed-vid-note" value={editForm.source_credibility_note} onChange={(e) => setEditForm({ ...editForm, source_credibility_note: e.target.value })} className="d360-input h-10" />
            </div>
            <div>
              <label htmlFor="ed-vid-disc" className="block text-xs font-bold mb-1">Educational disclaimer</label>
              <input id="ed-vid-disc" value={editForm.disclaimer} onChange={(e) => setEditForm({ ...editForm, disclaimer: e.target.value })} className="d360-input h-10" />
            </div>
            <div className="rounded-xl bg-warm-ivory border border-warm-border px-4 py-1">
              <ToggleSwitch checked={editForm.is_published} onChange={(v) => setEditForm({ ...editForm, is_published: v })} label="Published" description="Visible across Patient, Doctor, and Caregiver hubs" />
              <ToggleSwitch checked={editForm.is_featured} onChange={(v) => setEditForm({ ...editForm, is_featured: v })} label="Featured" description="Show in Featured Videos and Hub hero" />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditTarget(null)} className="d360-btn-secondary px-4 py-2 text-sm">Cancel</button>
              <button type="submit" disabled={saving} className="d360-btn-primary px-5 py-2 text-sm">{saving ? 'Saving…' : 'Save Changes'}</button>
            </div>
          </form>
        )}
      </ModalDialog>

      {/* Delete Confirmation Modal */}
      <ModalDialog open={Boolean(deleteTarget)} onClose={() => setDeleteTarget(null)} title="Remove Video?">
        <p className="text-sm text-muted-grey leading-relaxed">
          Remove <strong>{deleteTarget?.title}</strong> from the Video Learning Hub? Users’ saved Watch Later and completion records for this video will also be removed.
        </p>
        <div className="mt-6 flex justify-end gap-2.5">
          <button type="button" autoFocus onClick={() => setDeleteTarget(null)} className="d360-btn-secondary px-4 py-2 text-sm">Cancel</button>
          <button
            type="button"
            onClick={confirmDelete}
            className="px-4 py-2 rounded-xl bg-[#8E352A] hover:bg-[#742A21] text-white text-sm font-semibold"
          >
            Delete Video
          </button>
        </div>
      </ModalDialog>
    </div>
  );
};
