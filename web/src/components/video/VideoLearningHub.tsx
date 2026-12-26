import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  Bookmark,
  BookmarkCheck,
  CheckCircle2,
  Clock,
  Compass,
  Hand,
  HeartPulse,
  History,
  Layers,
  Play,
  PlayCircle,
  Search,
  ShieldCheck,
  Sparkles,
  Utensils,
  Wrench,
  X,
} from 'lucide-react';
import { apiRequest } from '../../lib/api';
import { EducationalVideoItem, VideoCategory } from '../../types';
import { AlertBox, EmptyState, LoadingSkeleton, useToast } from '../ui';
import { VideoPlayerView } from './VideoPlayerView';

type LearningTab = 'watch_later' | 'recently_watched' | 'completed';

const CATEGORY_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  sparkles: Sparkles,
  hand: Hand,
  utensils: Utensils,
  wrench: Wrench,
  'alert-circle': AlertCircle,
  layers: Layers,
  'heart-pulse': HeartPulse,
  compass: Compass,
};

function getCategoryIcon(iconKey: string) {
  return CATEGORY_ICONS[iconKey] || PlayCircle;
}

interface VideoCardProps {
  video: EducationalVideoItem;
  onOpen: (id: string) => void;
  onToggleSave: (video: EducationalVideoItem, e: React.MouseEvent) => void;
}

const VideoCard: React.FC<VideoCardProps> = ({ video, onOpen, onToggleSave }) => (
  <article className="group rounded-[20px] border border-warm-border bg-white shadow-card hover:shadow-elevated hover:border-mint-border transition-all overflow-hidden flex flex-col">
    <button
      type="button"
      onClick={() => onOpen(video.id)}
      className="relative aspect-video w-full overflow-hidden bg-soft-cream text-left"
      aria-label={`Watch ${video.title}`}
    >
      <img
        src={video.thumbnail_url}
        alt={video.title}
        loading="lazy"
        className="w-full h-full object-cover"
      />
      <div className="absolute inset-0 bg-gradient-to-t from-dark-forest/45 via-transparent to-transparent" />
      <span className="absolute bottom-2.5 right-2.5 px-2 py-0.5 rounded-lg bg-dark-forest/90 text-white text-[11px] font-bold tabular-nums">
        {video.duration_label}
      </span>
      <span className="absolute bottom-2.5 left-2.5 inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white/95 text-deep-teal text-[11px] font-bold shadow-sm">
        <Play className="w-3 h-3 fill-deep-teal" />
        Watch
      </span>
      {video.is_featured && (
        <span className="absolute top-2.5 left-2.5 px-2.5 py-0.5 rounded-full bg-deep-teal text-white text-[10px] font-bold shadow-sm">
          Featured
        </span>
      )}
      {video.is_completed && (
        <span className="absolute top-2.5 right-2.5 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-light-mint border border-mint-border text-deep-teal text-[10px] font-bold">
          <CheckCircle2 className="w-3 h-3" /> Done
        </span>
      )}
    </button>

    <div className="p-4 flex-1 flex flex-col justify-between gap-3">
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-semibold text-deep-teal truncate">{video.category_name}</span>
          <button
            type="button"
            onClick={(e) => onToggleSave(video, e)}
            aria-label={video.is_saved ? 'Remove from Watch Later' : 'Save to Watch Later'}
            className={`p-1.5 rounded-lg transition shrink-0 ${
              video.is_saved
                ? 'bg-light-mint text-deep-teal'
                : 'text-muted-grey hover:bg-soft-cream hover:text-charcoal'
            }`}
          >
            {video.is_saved ? <BookmarkCheck className="w-4 h-4" /> : <Bookmark className="w-4 h-4" />}
          </button>
        </div>

        <button
          type="button"
          onClick={() => onOpen(video.id)}
          className="text-left font-display text-sm sm:text-[0.95rem] font-bold text-charcoal group-hover:text-deep-teal transition leading-snug line-clamp-2"
        >
          {video.title}
        </button>

        <p className="text-xs text-muted-grey truncate">{video.channel_name}</p>
      </div>

      <div className="flex items-center justify-between gap-2 pt-2 border-t border-[#F0ECE3] text-[11px] text-muted-grey">
        <span className="inline-flex items-center gap-1 tabular-nums">
          <Clock className="w-3 h-3 text-deep-teal" />
          {video.duration_label}
        </span>
        {video.availability_status !== 'available' && (
          <span className="font-semibold text-[#7A4E0D]">External link</span>
        )}
      </div>
    </div>
  </article>
);

export const VideoLearningHub: React.FC<{ subtitle?: string }> = ({
  subtitle = 'Guided, dentist-curated videos for confident denture care, hygiene, eating, and long-term gum comfort.',
}) => {
  const { pushToast } = useToast();
  const [categories, setCategories] = useState<VideoCategory[]>([]);
  const [videos, setVideos] = useState<EducationalVideoItem[]>([]);
  const [featured, setFeatured] = useState<EducationalVideoItem[]>([]);
  const [myLearning, setMyLearning] = useState<{
    watch_later: EducationalVideoItem[];
    recently_watched: EducationalVideoItem[];
    completed: EducationalVideoItem[];
  }>({ watch_later: [], recently_watched: [], completed: [] });

  const [selectedCategory, setSelectedCategory] = useState<string>('');
  const [searchInput, setSearchInput] = useState<string>('');
  const [appliedSearch, setAppliedSearch] = useState<string>('');
  const [learningTab, setLearningTab] = useState<LearningTab>('watch_later');
  const [activeVideoId, setActiveVideoId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadLibrary = useCallback(async () => {
    setError(null);
    const params = new URLSearchParams({ limit: '48', sort: 'recent' });
    if (selectedCategory) params.set('category', selectedCategory);
    if (appliedSearch.trim()) params.set('q', appliedSearch.trim());

    try {
      const [cats, listRes, featRes, myRes] = await Promise.all([
        apiRequest<VideoCategory[]>('/videos/categories'),
        apiRequest<{ total: number; items: EducationalVideoItem[] }>(`/videos?${params.toString()}`),
        apiRequest<EducationalVideoItem[]>('/videos/featured?limit=6'),
        apiRequest<{
          watch_later: EducationalVideoItem[];
          recently_watched: EducationalVideoItem[];
          completed: EducationalVideoItem[];
        }>('/videos/my-learning'),
      ]);
      setCategories(cats);
      setVideos(listRes.items);
      setFeatured(featRes);
      setMyLearning(myRes);
    } catch (err: any) {
      setError(err.message || 'Unable to load the Video Learning Hub.');
    } finally {
      setLoading(false);
    }
  }, [selectedCategory, appliedSearch]);

  useEffect(() => {
    loadLibrary();
  }, [loadLibrary]);

  const handleToggleSave = async (video: EducationalVideoItem, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      const res = await apiRequest<{ is_saved: boolean }>(`/videos/${video.id}/save`, {
        method: video.is_saved ? 'DELETE' : 'POST',
      });
      pushToast('success', res.is_saved ? 'Saved to Watch Later.' : 'Removed from Watch Later.');
      await loadLibrary();
    } catch (err: any) {
      pushToast('error', err.message || 'Could not update Watch Later.');
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setAppliedSearch(searchInput.trim());
  };

  const clearFilters = () => {
    setSearchInput('');
    setAppliedSearch('');
    setSelectedCategory('');
  };

  const videosByCategory = useMemo(() => {
    const grouped: Record<string, EducationalVideoItem[]> = {};
    for (const v of videos) {
      if (!grouped[v.category_slug]) grouped[v.category_slug] = [];
      grouped[v.category_slug].push(v);
    }
    return grouped;
  }, [videos]);

  const heroVideo = featured[0] || videos[0] || null;
  const activeLearningList = myLearning[learningTab];
  const isFiltered = Boolean(selectedCategory || appliedSearch);
  const selectedCatObj = categories.find((c) => c.slug === selectedCategory);

  if (activeVideoId) {
    return (
      <VideoPlayerView
        videoId={activeVideoId}
        onBack={() => setActiveVideoId(null)}
        onSelectVideo={(id) => setActiveVideoId(id)}
        onProgressChanged={loadLibrary}
      />
    );
  }

  return (
    <div className="space-y-7 d360-view-enter">
      {/* A. HERO — Learn. Care. Smile. */}
      <section className="d360-hero-surface rounded-[28px] p-6 sm:p-8 text-white shadow-hero grid grid-cols-1 lg:grid-cols-12 gap-7 items-center">
        <div className="lg:col-span-7 space-y-4">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/[0.12] border border-white/[0.18] text-xs font-semibold text-light-mint">
            <PlayCircle className="w-3.5 h-3.5" aria-hidden="true" />
            Denture 360 Video Learning Hub
          </span>
          <h1 className="font-display text-3xl sm:text-4xl lg:text-[2.6rem] font-bold tracking-tight leading-[1.12] text-white">
            Learn. Care. Smile.
          </h1>
          <p className="text-base text-light-mint/[0.92] leading-relaxed max-w-xl">{subtitle}</p>
          <div className="flex flex-wrap items-center gap-3 pt-1 text-xs text-light-mint/90">
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-dark-forest/50 border border-white/15">
              <Layers className="w-3.5 h-3.5" /> {categories.length || 8} Guided Topics
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-dark-forest/50 border border-white/15">
              <ShieldCheck className="w-3.5 h-3.5" /> Admin-Reviewed Library
            </span>
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-dark-forest/50 border border-white/15 tabular-nums">
              <CheckCircle2 className="w-3.5 h-3.5" /> {myLearning.completed.length} Completed
            </span>
          </div>
        </div>

        {/* Hero Featured Video Spotlight */}
        <div className="lg:col-span-5">
          {heroVideo ? (
            <button
              type="button"
              onClick={() => setActiveVideoId(heroVideo.id)}
              className="w-full text-left rounded-[20px] bg-white border border-white/25 overflow-hidden shadow-elevated group transition active:scale-[0.99]"
            >
              <div className="relative aspect-video bg-soft-cream overflow-hidden">
                <img
                  src={heroVideo.thumbnail_url}
                  alt={heroVideo.title}
                  className="w-full h-full object-cover"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-dark-forest/60 via-transparent to-transparent" />
                <span className="absolute inset-0 flex items-center justify-center">
                  <span className="w-12 h-12 rounded-full bg-white/95 text-deep-teal flex items-center justify-center shadow-elevated group-hover:scale-105 transition">
                    <Play className="w-5 h-5 fill-deep-teal ml-0.5" />
                  </span>
                </span>
                <span className="absolute bottom-2.5 right-2.5 px-2 py-0.5 rounded-md bg-dark-forest/90 text-white text-[11px] font-bold tabular-nums">
                  {heroVideo.duration_label}
                </span>
              </div>
              <div className="p-4 text-charcoal">
                <p className="text-[11px] font-bold text-deep-teal">
                  {featured.length > 0 ? 'Featured Video' : 'Latest Approved Video'} · {heroVideo.category_name}
                </p>
                <p className="font-display text-sm font-bold leading-snug line-clamp-2 mt-1">
                  {heroVideo.title}
                </p>
                <p className="text-xs text-muted-grey mt-1 truncate">{heroVideo.channel_name}</p>
              </div>
            </button>
          ) : (
            <div className="rounded-[20px] bg-dark-forest/50 border border-white/15 p-6 text-center space-y-2.5">
              <div className="w-12 h-12 rounded-2xl bg-white/[0.12] text-light-mint flex items-center justify-center mx-auto">
                <PlayCircle className="w-6 h-6" />
              </div>
              <h2 className="font-display text-base font-bold text-white">Library ready for curated videos</h2>
              <p className="text-xs text-light-mint/[0.85] leading-relaxed">
                Administrators review and approve trusted dental videos before they appear here.
              </p>
            </div>
          )}
        </div>
      </section>

      {error && <AlertBox kind="error" onDismiss={() => setError(null)}>{error}</AlertBox>}

      {/* B. SEARCH & CATEGORY FILTER */}
      <section className="d360-card p-4 sm:p-5 space-y-3.5">
        <form onSubmit={handleSearchSubmit} className="flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-subtle-grey absolute left-3.5 top-3.5" aria-hidden="true" />
            <input
              type="search"
              aria-label="Search educational videos"
              placeholder="Search videos by keyword, topic, or channel…"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="d360-input h-11 pl-10 pr-10"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('');
                  setAppliedSearch('');
                }}
                aria-label="Clear search query"
                className="absolute right-2.5 top-2.5 p-1 rounded-lg text-muted-grey hover:bg-soft-cream"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
          <button type="submit" className="d360-btn-primary px-5 h-11 text-sm shrink-0">
            Search Videos
          </button>
          {isFiltered && (
            <button type="button" onClick={clearFilters} className="d360-btn-secondary px-4 h-11 text-sm shrink-0">
              Clear filters
            </button>
          )}
        </form>

        <div className="flex flex-wrap gap-2" role="group" aria-label="Filter videos by category">
          <button
            type="button"
            onClick={() => setSelectedCategory('')}
            className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition ${
              !selectedCategory
                ? 'bg-deep-teal text-white border-deep-teal'
                : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
            }`}
          >
            All Categories
          </button>
          {categories.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setSelectedCategory(cat.slug)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition inline-flex items-center gap-1.5 ${
                selectedCategory === cat.slug
                  ? 'bg-deep-teal text-white border-deep-teal'
                  : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
              }`}
            >
              <span>{cat.name}</span>
              <span
                className={`text-[10px] tabular-nums px-1.5 py-0.5 rounded-full ${
                  selectedCategory === cat.slug ? 'bg-white/20 text-white' : 'bg-soft-cream text-muted-grey'
                }`}
              >
                {cat.video_count}
              </span>
            </button>
          ))}
        </div>
      </section>

      {loading ? (
        <LoadingSkeleton variant="dashboard" />
      ) : (
        <>
          {/* Filtered Search / Category Results */}
          {isFiltered && (
            <section className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-display text-xl font-bold text-charcoal">
                    {selectedCatObj ? selectedCatObj.name : `Results for “${appliedSearch}”`}
                  </h2>
                  <p className="text-xs text-muted-grey tabular-nums">
                    {videos.length} approved {videos.length === 1 ? 'video' : 'videos'} found
                  </p>
                </div>
                <button type="button" onClick={clearFilters} className="text-xs font-bold text-deep-teal hover:underline">
                  Show full library
                </button>
              </div>
              {videos.length === 0 ? (
                <EmptyState
                  icon={<Search className="w-5 h-5" />}
                  title="No matching videos yet"
                  description="Try a broader keyword or clear your filter to browse all approved denture care topics."
                  action={
                    <button type="button" onClick={clearFilters} className="d360-btn-primary px-4 py-2 text-sm">
                      Reset Filters
                    </button>
                  }
                />
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                  {videos.map((v) => (
                    <VideoCard key={v.id} video={v} onOpen={setActiveVideoId} onToggleSave={handleToggleSave} />
                  ))}
                </div>
              )}
            </section>
          )}

          {/* C. Featured Videos (when unfiltered) */}
          {!isFiltered && featured.length > 0 && (
            <section className="space-y-4">
              <div>
                <h2 className="font-display text-xl font-bold text-charcoal">Featured Videos</h2>
                <p className="text-xs text-muted-grey mt-0.5">Highlighted by the Denture 360 care team</p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                {featured.map((v) => (
                  <VideoCard key={v.id} video={v} onOpen={setActiveVideoId} onToggleSave={handleToggleSave} />
                ))}
              </div>
            </section>
          )}

          {/* D. Browse Categories — All 8 Required Topics */}
          {!isFiltered && (
            <section className="space-y-4">
              <div>
                <h2 className="font-display text-xl font-bold text-charcoal">Browse Categories</h2>
                <p className="text-xs text-muted-grey mt-0.5">
                  Explore practical guidance across all 8 stages of denture care
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                {categories.map((cat) => {
                  const Icon = getCategoryIcon(cat.icon_key);
                  return (
                    <button
                      key={cat.id}
                      type="button"
                      onClick={() => setSelectedCategory(cat.slug)}
                      className="text-left rounded-[18px] border border-warm-border bg-soft-cream/60 hover:bg-light-mint/70 hover:border-mint-border p-5 transition-all flex flex-col justify-between gap-3 active:scale-[0.99]"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="w-10 h-10 rounded-xl bg-white border border-warm-border text-deep-teal flex items-center justify-center shrink-0 shadow-sm">
                          <Icon className="w-5 h-5" aria-hidden="true" />
                        </span>
                        <span className="text-[11px] font-bold text-deep-teal bg-white border border-warm-border px-2.5 py-0.5 rounded-full tabular-nums">
                          {cat.video_count} {cat.video_count === 1 ? 'video' : 'videos'}
                        </span>
                      </div>
                      <div>
                        <h3 className="font-display text-sm font-bold text-charcoal leading-snug">{cat.name}</h3>
                        <p className="text-xs text-muted-grey mt-1 leading-relaxed line-clamp-2">{cat.description}</p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>
          )}

          {/* E. Recently Added */}
          {!isFiltered && (
            <section className="space-y-4">
              <div>
                <h2 className="font-display text-xl font-bold text-charcoal">Recently Added</h2>
                <p className="text-xs text-muted-grey mt-0.5">Latest admin-approved educational videos</p>
              </div>
              {videos.length === 0 ? (
                <EmptyState
                  icon={<PlayCircle className="w-6 h-6" />}
                  title="No approved videos published yet"
                  description="Once an administrator searches YouTube, verifies source quality, and approves videos inside the Admin Portal → Video Library, they will appear here automatically."
                />
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                  {videos.slice(0, 6).map((v) => (
                    <VideoCard key={v.id} video={v} onOpen={setActiveVideoId} onToggleSave={handleToggleSave} />
                  ))}
                </div>
              )}
            </section>
          )}

          {/* Category-specific Sections (for categories that have approved videos) */}
          {!isFiltered &&
            categories
              .filter((cat) => (videosByCategory[cat.slug] || []).length > 0)
              .map((cat) => (
                <section key={`sec-${cat.id}`} className="space-y-4 pt-2">
                  <div className="flex items-end justify-between gap-2">
                    <div>
                      <h2 className="font-display text-lg font-bold text-charcoal">{cat.name}</h2>
                      <p className="text-xs text-muted-grey mt-0.5">{cat.description}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedCategory(cat.slug)}
                      className="text-xs font-bold text-deep-teal hover:underline whitespace-nowrap shrink-0"
                    >
                      View all →
                    </button>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                    {videosByCategory[cat.slug].slice(0, 3).map((v) => (
                      <VideoCard key={v.id} video={v} onOpen={setActiveVideoId} onToggleSave={handleToggleSave} />
                    ))}
                  </div>
                </section>
              ))}

          {/* F. My Learning — Watch Later, Recently Watched, Completed */}
          <section className="d360-card p-6 space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="font-display text-xl font-bold text-charcoal">My Learning</h2>
                <p className="text-xs text-muted-grey mt-0.5">
                  Private to your account — your saved list and progress stay synced across sessions.
                </p>
              </div>
              <div className="inline-flex flex-wrap gap-1.5 p-1 rounded-xl bg-soft-cream border border-warm-border">
                {(
                  [
                    ['watch_later', 'Watch Later', myLearning.watch_later.length, Bookmark],
                    ['recently_watched', 'Recently Watched', myLearning.recently_watched.length, History],
                    ['completed', 'Completed', myLearning.completed.length, CheckCircle2],
                  ] as const
                ).map(([id, lbl, count, Icon]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setLearningTab(id)}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                      learningTab === id ? 'bg-white text-deep-teal shadow-sm' : 'text-muted-grey hover:text-charcoal'
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {lbl}
                    <span className="tabular-nums opacity-75">({count})</span>
                  </button>
                ))}
              </div>
            </div>

            {activeLearningList.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-warm-border bg-warm-ivory p-7 text-center text-sm text-muted-grey">
                {learningTab === 'watch_later'
                  ? 'Bookmark any video with the Watch Later icon to save it here.'
                  : learningTab === 'recently_watched'
                  ? 'Videos you open will automatically appear in your private watch history.'
                  : 'Click "Mark as Completed" on any video page to track finished lessons.'}
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                {activeLearningList.map((v) => (
                  <VideoCard key={`ml-${learningTab}-${v.id}`} video={v} onOpen={setActiveVideoId} onToggleSave={handleToggleSave} />
                ))}
              </div>
            )}
          </section>

          {/* Medical Educational Disclaimer */}
          <div className="rounded-[20px] bg-light-mint/70 border border-mint-border p-5 flex items-start gap-3 text-xs sm:text-sm text-charcoal leading-relaxed">
            <ShieldCheck className="w-5 h-5 text-deep-teal mt-0.5 shrink-0" aria-hidden="true" />
            <span>
              <strong>Educational Disclaimer:</strong> Videos in the Denture 360 Video Learning Hub are for general educational purposes and do not replace professional dental consultation. External YouTube videos are curated by administrators and are not individually certified as medical diagnosis. Always follow your dentist’s personalized guidance.
            </span>
          </div>
        </>
      )}
    </div>
  );
};
