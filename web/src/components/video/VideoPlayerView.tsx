import React, { useEffect, useState } from 'react';
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  CheckCircle2,
  Clock,
  ExternalLink,
  AlertTriangle,
  ShieldCheck,
  Play,
  Tv,
} from 'lucide-react';
import { apiRequest, formatShortDate } from '../../lib/api';
import { EducationalVideoItem } from '../../types';
import { LoadingSkeleton, StatusBadge, useToast } from '../ui';

interface VideoPlayerViewProps {
  videoId: string;
  onBack: () => void;
  onSelectVideo: (id: string) => void;
  onProgressChanged: () => void;
}

export const VideoPlayerView: React.FC<VideoPlayerViewProps> = ({
  videoId,
  onBack,
  onSelectVideo,
  onProgressChanged,
}) => {
  const { pushToast } = useToast();
  const [video, setVideo] = useState<EducationalVideoItem | null>(null);
  const [related, setRelated] = useState<EducationalVideoItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busySave, setBusySave] = useState(false);
  const [busyComplete, setBusyComplete] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    apiRequest<{ video: EducationalVideoItem; related: EducationalVideoItem[] }>(`/videos/${videoId}`)
      .then((res) => {
        if (!active) return;
        setVideo(res.video);
        setRelated(res.related);
        // Record watch event silently so Recently Watched persists across sessions
        apiRequest(`/videos/${videoId}/watch`, { method: 'POST' })
          .then(() => onProgressChanged())
          .catch(() => {});
      })
      .catch((err: any) => {
        if (active) setError(err.message || 'Unable to load this video.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [videoId]);

  const toggleSave = async () => {
    if (!video || busySave) return;
    setBusySave(true);
    try {
      const res = await apiRequest<{ is_saved: boolean }>(`/videos/${video.id}/save`, {
        method: video.is_saved ? 'DELETE' : 'POST',
      });
      setVideo((prev) => (prev ? { ...prev, is_saved: res.is_saved } : prev));
      pushToast('success', res.is_saved ? 'Saved to Watch Later.' : 'Removed from Watch Later.');
      onProgressChanged();
    } catch (err: any) {
      pushToast('error', err.message || 'Could not update Watch Later.');
    } finally {
      setBusySave(false);
    }
  };

  const toggleComplete = async () => {
    if (!video || busyComplete) return;
    setBusyComplete(true);
    try {
      const res = await apiRequest<{ is_completed: boolean }>(`/videos/${video.id}/complete`, {
        method: video.is_completed ? 'DELETE' : 'POST',
      });
      setVideo((prev) => (prev ? { ...prev, is_completed: res.is_completed } : prev));
      pushToast(
        'success',
        res.is_completed ? 'Marked as completed in your learning history.' : 'Removed from completed videos.',
      );
      onProgressChanged();
    } catch (err: any) {
      pushToast('error', err.message || 'Could not update completion status.');
    } finally {
      setBusyComplete(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-5">
        <button type="button" onClick={onBack} className="inline-flex items-center gap-1.5 text-sm font-semibold text-deep-teal hover:underline">
          <ArrowLeft className="w-4 h-4" /> Back to Video Learning Hub
        </button>
        <LoadingSkeleton variant="dashboard" />
      </div>
    );
  }

  if (error || !video) {
    return (
      <div className="space-y-4">
        <button type="button" onClick={onBack} className="inline-flex items-center gap-1.5 text-sm font-semibold text-deep-teal hover:underline">
          <ArrowLeft className="w-4 h-4" /> Back to Video Learning Hub
        </button>
        <div className="d360-card p-8 text-center space-y-3">
          <AlertTriangle className="w-8 h-8 text-[#8E352A] mx-auto" />
          <h2 className="font-display text-lg font-bold text-charcoal">Video unavailable</h2>
          <p className="text-sm text-muted-grey max-w-md mx-auto">
            {error || 'This video may have been removed, made private, or unpublished by an administrator.'}
          </p>
        </div>
      </div>
    );
  }

  const canEmbed = video.is_embeddable && video.availability_status === 'available';
  const watchUrl = `https://www.youtube.com/watch?v=${encodeURIComponent(video.youtube_video_id)}`;

  return (
    <div className="space-y-6 d360-view-enter">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border border-warm-border bg-white hover:bg-soft-cream text-sm font-semibold text-deep-teal transition"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Video Learning Hub
        </button>
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-light-mint border border-mint-border text-xs font-semibold text-deep-teal">
          {video.category_name}
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Main Player Column */}
        <div className="lg:col-span-8 space-y-5">
          <div className="rounded-[22px] overflow-hidden border border-warm-border bg-dark-forest shadow-elevated">
            {canEmbed ? (
              <div className="relative w-full aspect-video bg-black">
                <iframe
                  title={video.title}
                  src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(video.youtube_video_id)}?rel=0&modestbranding=1`}
                  className="absolute inset-0 w-full h-full border-0"
                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                  referrerPolicy="strict-origin-when-cross-origin"
                  allowFullScreen
                />
              </div>
            ) : (
              <div className="aspect-video w-full flex flex-col items-center justify-center p-8 text-center bg-soft-cream text-charcoal space-y-4">
                <div className="w-14 h-14 rounded-2xl bg-[#FBF3E4] border border-[#EBD8B4] text-[#7A4E0D] flex items-center justify-center">
                  <AlertTriangle className="w-7 h-7" />
                </div>
                <div className="space-y-1.5 max-w-md">
                  <h2 className="font-display text-lg font-bold text-charcoal">
                    {video.availability_status === 'restricted'
                      ? 'Embedding is disabled by the video owner'
                      : 'This YouTube video is currently unavailable'}
                  </h2>
                  <p className="text-sm text-muted-grey leading-relaxed">
                    {video.availability_status === 'restricted'
                      ? 'YouTube allows playback of this video only directly on YouTube. You can open it safely in a new tab.'
                      : 'The video may have been deleted, set to private, or restricted on YouTube. Please try another educational video in this category.'}
                  </p>
                </div>
                <a
                  href={watchUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="d360-btn-primary px-5 py-2.5 text-sm"
                >
                  Open on YouTube
                  <ExternalLink className="w-4 h-4" />
                </a>
              </div>
            )}
          </div>

          {/* Metadata & Actions */}
          <div className="d360-card p-6 space-y-5">
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center gap-2">
                {video.is_featured && (
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-deep-teal text-white text-[11px] font-semibold">
                    Featured
                  </span>
                )}
                <StatusBadge
                  status={canEmbed ? 'approved' : video.availability_status === 'restricted' ? 'pending' : 'denied'}
                  label={canEmbed ? 'Available to embed' : video.availability_status === 'restricted' ? 'Watch on YouTube' : 'Unavailable'}
                  dot
                />
                <span className="inline-flex items-center gap-1 text-xs font-medium text-muted-grey tabular-nums">
                  <Clock className="w-3.5 h-3.5 text-deep-teal" />
                  {video.duration_label}
                </span>
              </div>

              <h1 className="font-display text-2xl sm:text-[1.7rem] font-bold text-charcoal leading-tight">
                {video.title}
              </h1>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-grey">
                <span className="inline-flex items-center gap-1.5 font-semibold text-charcoal">
                  <Tv className="w-4 h-4 text-deep-teal" />
                  {video.channel_name}
                </span>
                {video.published_at_youtube && (
                  <span className="text-xs tabular-nums">Published {formatShortDate(video.published_at_youtube)}</span>
                )}
                {video.source_credibility_note && (
                  <span className="text-xs bg-soft-cream border border-warm-border px-2.5 py-0.5 rounded-full text-charcoal">
                    {video.source_credibility_note}
                  </span>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                disabled={busySave}
                onClick={toggleSave}
                className={video.is_saved ? 'd360-btn-mint px-5 py-2.5 text-sm' : 'd360-btn-secondary px-5 py-2.5 text-sm'}
              >
                {video.is_saved ? <BookmarkCheck className="w-4 h-4" /> : <Bookmark className="w-4 h-4" />}
                {video.is_saved ? 'Saved to Watch Later' : 'Save to Watch Later'}
              </button>

              <button
                type="button"
                disabled={busyComplete}
                onClick={toggleComplete}
                className={video.is_completed ? 'd360-btn-primary px-5 py-2.5 text-sm bg-emerald hover:bg-[#327564]' : 'd360-btn-primary px-5 py-2.5 text-sm'}
              >
                <CheckCircle2 className="w-4 h-4" />
                {video.is_completed ? 'Completed' : 'Mark as Completed'}
              </button>

              <a
                href={watchUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="d360-btn-secondary px-4 py-2.5 text-sm"
              >
                Watch on YouTube
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>

            {video.description && (
              <div className="pt-4 border-t border-[#F0ECE3]">
                <h2 className="font-display text-sm font-bold text-charcoal mb-2">About this video</h2>
                <p className="text-sm text-muted-grey leading-relaxed whitespace-pre-line max-w-[72ch]">
                  {video.description}
                </p>
              </div>
            )}

            <div className="rounded-xl bg-soft-cream/80 border border-warm-border p-4 flex items-start gap-3 text-xs text-muted-grey leading-relaxed">
              <ShieldCheck className="w-4 h-4 text-emerald mt-0.5 shrink-0" aria-hidden="true" />
              <span>
                <strong className="text-charcoal">Educational Disclaimer:</strong>{' '}
                {video.disclaimer || 'Videos are for general educational purposes and do not replace professional dental consultation.'}
              </span>
            </div>
          </div>
        </div>

        {/* Related Videos Rail */}
        <aside className="lg:col-span-4 space-y-4">
          <div className="d360-card-cream p-5 space-y-4">
            <div>
              <h2 className="font-display text-base font-bold text-charcoal">More in {video.category_name}</h2>
              <p className="text-xs text-muted-grey mt-0.5">Curated educational videos in this topic</p>
            </div>

            {related.length === 0 ? (
              <p className="text-xs text-muted-grey py-4">
                No other videos are published in this category yet.
              </p>
            ) : (
              <div className="space-y-3">
                {related.map((rv) => (
                  <button
                    key={rv.id}
                    type="button"
                    onClick={() => onSelectVideo(rv.id)}
                    className="w-full text-left rounded-2xl bg-white border border-warm-border hover:border-deep-teal p-2.5 flex items-start gap-3 transition active:scale-[0.99]"
                  >
                    <div className="relative w-28 aspect-video rounded-xl overflow-hidden bg-soft-cream shrink-0">
                      <img
                        src={rv.thumbnail_url}
                        alt={rv.title}
                        loading="lazy"
                        className="w-full h-full object-cover"
                      />
                      <span className="absolute bottom-1 right-1 px-1.5 py-0.5 rounded bg-dark-forest/90 text-white text-[10px] font-semibold tabular-nums">
                        {rv.duration_label}
                      </span>
                      <span className="absolute inset-0 flex items-center justify-center bg-black/15 opacity-0 hover:opacity-100 transition">
                        <Play className="w-5 h-5 text-white fill-white" />
                      </span>
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-bold text-charcoal line-clamp-2 leading-snug">{rv.title}</p>
                      <p className="text-[11px] text-muted-grey truncate mt-1">{rv.channel_name}</p>
                      {rv.is_completed && (
                        <span className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald mt-1">
                          <CheckCircle2 className="w-3 h-3" /> Completed
                        </span>
                      )}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
};
