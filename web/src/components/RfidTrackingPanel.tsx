import React, { useEffect, useState } from 'react';
import {
  Radio,
  Plus,
  RefreshCw,
  MapPin,
  Clock,
  Activity,
  Cpu,
  BedDouble,
  Droplets,
  Utensils,
  ShieldCheck,
} from 'lucide-react';
import { apiRequest, formatDateTime } from '../lib/api';
import { DentureRecord, TrackerRecord } from '../types';
import { AlertBox, EmptyState, LoadingSkeleton, SimulatedNoticeBanner, StatusBadge, useToast } from './ui';

interface DetectionRow {
  id: string;
  reader_name: string;
  reader_code: string;
  reported_location: string;
  signal_strength_rssi: number | null;
  proximity_zone: string;
  is_simulated: boolean;
  data_source: string;
  alert_generated: boolean;
  notes?: string | null;
  detected_at: string;
}

interface ReaderItem {
  id: string;
  reader_code: string;
  name: string;
  location_label: string;
  room_label?: string | null;
  is_online: boolean;
  is_simulated: boolean;
}

function getZoneIcon(text: string) {
  const s = text.toLowerCase();
  if (s.includes('bed') || s.includes('nightstand')) return BedDouble;
  if (s.includes('bath') || s.includes('vanity') || s.includes('wash')) return Droplets;
  if (s.includes('din') || s.includes('kitchen') || s.includes('living')) return Utensils;
  return Radio;
}

export const RfidTrackingPanel: React.FC<{
  patientId?: string;
  dentures?: DentureRecord[];
  allowRegister?: boolean;
}> = ({ patientId, dentures = [], allowRegister = true }) => {
  const { pushToast } = useToast();
  const [trackers, setTrackers] = useState<TrackerRecord[]>([]);
  const [readers, setReaders] = useState<ReaderItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [history, setHistory] = useState<DetectionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ kind: 'success' | 'error'; msg: string } | null>(null);

  const [simReader, setSimReader] = useState('');
  const [simZone, setSimZone] = useState<'immediate' | 'near' | 'out_of_range'>('immediate');
  const [simNotes, setSimNotes] = useState('Simulated proximity event for Phase 1 demonstration.');

  const [regDentureId, setRegDentureId] = useState('');
  const [regTagUid, setRegTagUid] = useState('');
  const [regLabel, setRegLabel] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [tList, rList] = await Promise.all([
        apiRequest<TrackerRecord[]>(patientId ? `/trackers?patient_id=${patientId}` : '/trackers'),
        apiRequest<ReaderItem[]>('/trackers/readers'),
      ]);
      setTrackers(tList);
      setReaders(rList);
      if (rList.length > 0 && !simReader) setSimReader(rList[0].reader_code);
      if (tList.length > 0) {
        const chosen = selectedId && tList.some((t) => t.id === selectedId) ? selectedId : tList[0].id;
        setSelectedId(chosen);
        const h = await apiRequest<DetectionRow[]>(`/trackers/${chosen}/history`);
        setHistory(h);
      } else {
        setHistory([]);
      }
    } catch (err: any) {
      setFeedback({ kind: 'error', msg: err.message });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [patientId]);

  const selectTracker = async (id: string) => {
    setSelectedId(id);
    try {
      const h = await apiRequest<DetectionRow[]>(`/trackers/${id}/history`);
      setHistory(h);
    } catch (err: any) {
      setFeedback({ kind: 'error', msg: err.message });
    }
  };

  const simulateDetection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId || !simReader) return;
    setFeedback(null);
    try {
      const det = await apiRequest<DetectionRow>('/trackers/detections', {
        method: 'POST',
        body: JSON.stringify({
          tracker_id: selectedId,
          reader_code: simReader,
          proximity_zone: simZone,
          notes: simNotes,
        }),
      });
      const msg = det.alert_generated
        ? `Simulated out-of-range detection logged at ${det.reported_location}. Caregiver alert sent.`
        : `Simulated detection logged at ${det.reported_location} (${det.proximity_zone}).`;
      setFeedback({ kind: 'success', msg });
      pushToast('success', msg);
      await loadData();
    } catch (err: any) {
      setFeedback({ kind: 'error', msg: err.message });
      pushToast('error', err.message);
    }
  };

  const registerTag = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!regDentureId || !regTagUid.trim() || !regLabel.trim()) return;
    setFeedback(null);
    try {
      await apiRequest('/trackers/register', {
        method: 'POST',
        body: JSON.stringify({
          denture_id: regDentureId,
          tag_uid: regTagUid.trim(),
          label: regLabel.trim(),
        }),
      });
      setRegTagUid('');
      setRegLabel('');
      setFeedback({ kind: 'success', msg: 'Simulated RFID tag paired with denture.' });
      pushToast('success', 'Simulated RFID tag paired with denture.');
      await loadData();
    } catch (err: any) {
      setFeedback({ kind: 'error', msg: err.message });
    }
  };

  const selectedTracker = trackers.find((t) => t.id === selectedId) || null;
  const untaggedDentures = dentures.filter((d) => !trackers.some((t) => t.denture_id === d.id));
  const latestDet = history[0] || null;

  if (loading) return <LoadingSkeleton variant="dashboard" />;

  return (
    <div className="space-y-5">
      <SimulatedNoticeBanner />
      {feedback && <AlertBox kind={feedback.kind} onDismiss={() => setFeedback(null)}>{feedback.msg}</AlertBox>}

      {trackers.length === 0 ? (
        <EmptyState
          icon={<Radio className="w-5 h-5" />}
          title="No RFID tag paired yet"
          description="Pair a simulated Phase 1 tag with a registered denture to inspect indoor reader zones, detection logs, and caregiver alerts."
        />
      ) : (
        <>
          {/* Indoor Proximity Zone Map + Selected Denture Tag Card */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
            <div className="lg:col-span-8 d360-card p-5 sm:p-6 flex flex-col justify-between gap-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="font-display text-lg font-bold text-charcoal">Indoor Proximity Zone Map</h3>
                  <p className="text-xs text-muted-grey mt-0.5">
                    Configured stationary RFID reader stations ({readers.length} online) — proximity only, not GPS.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs text-muted-grey">
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-deep-teal" /> Immediate
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#C98821]" /> Near
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-subtle-grey" /> Standby
                  </span>
                </div>
              </div>

              <div className="rounded-2xl bg-soft-cream/[0.85] border border-warm-border p-4 grid grid-cols-1 sm:grid-cols-3 gap-3.5">
                {readers.map((r) => {
                  const isLastReader = selectedTracker?.last_reader?.reader_code === r.reader_code;
                  const lastDetAtReader = history.find((d) => d.reader_code === r.reader_code);
                  const zoneState = isLastReader
                    ? latestDet?.proximity_zone || 'immediate'
                    : lastDetAtReader
                    ? 'standby'
                    : 'idle';
                  const Icon = getZoneIcon(`${r.name} ${r.location_label}`);
                  const isImmediate = isLastReader && zoneState === 'immediate';
                  const isNear = isLastReader && zoneState === 'near';
                  const isOut = isLastReader && zoneState === 'out_of_range';

                  return (
                    <div
                      key={r.id}
                      className={`rounded-2xl p-4 flex flex-col justify-between gap-4 border transition-all ${
                        isImmediate
                          ? 'bg-white border-deep-teal shadow-card ring-1 ring-deep-teal/20'
                          : isNear
                          ? 'bg-white border-[#D9B166] shadow-sm'
                          : isOut
                          ? 'bg-[#FCEEEC] border-[#EACDC8]'
                          : 'bg-warm-ivory/80 border-warm-border'
                      }`}
                    >
                      <div className="flex flex-col items-start gap-1.5">
                        <StatusBadge
                          status={isLastReader ? zoneState : r.is_online ? 'standby' : 'disconnected'}
                          label={isLastReader ? zoneState.replace(/_/g, ' ') : r.is_online ? 'Idle' : 'Offline'}
                        />
                        <span className="text-[11px] font-semibold text-muted-grey uppercase tracking-wide leading-tight">
                          {r.room_label || r.reader_code}
                        </span>
                      </div>

                      <div className="flex flex-col items-center py-2 text-center">
                        <div className="relative flex items-center justify-center">
                          {isImmediate && (
                            <span
                              className="d360-pulse-ring absolute w-14 h-14 rounded-full bg-emerald/35"
                              aria-hidden="true"
                            />
                          )}
                          <span
                            className={`relative w-12 h-12 rounded-full flex items-center justify-center ${
                              isImmediate
                                ? 'bg-deep-teal text-white'
                                : isNear
                                ? 'bg-[#FBF3E4] text-[#7D5210] border border-[#EBD8B4]'
                                : isOut
                                ? 'bg-[#F7DDD8] text-[#8E352A]'
                                : 'bg-soft-cream text-muted-grey border border-warm-border'
                            }`}
                          >
                            <Icon className="w-5 h-5" aria-hidden="true" />
                          </span>
                        </div>
                        <p className="mt-3 text-sm font-bold text-charcoal leading-tight">{r.name}</p>
                        <p className="text-xs text-muted-grey mt-0.5">{r.location_label}</p>
                      </div>

                      <div className="pt-2 border-t border-warm-border/70 flex items-center justify-between text-[11px] text-muted-grey tabular-nums">
                        <span>{lastDetAtReader ? `${lastDetAtReader.signal_strength_rssi ?? '—'} dBm` : 'No recent ping'}</span>
                        <span>{lastDetAtReader ? formatDateTime(lastDetAtReader.detected_at).split(',')[1]?.trim() || 'Logged' : 'Ready'}</span>
                      </div>
                    </div>
                  );
                })}
              </div>

              {trackers.length > 1 && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {trackers.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => selectTracker(t.id)}
                      className={`px-3 py-1.5 rounded-xl border text-xs font-semibold transition ${
                        t.id === selectedId
                          ? 'bg-deep-teal text-white border-deep-teal'
                          : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
                      }`}
                    >
                      {t.label} · <span className="font-mono">{t.tag_uid}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Selected Denture Tag Card */}
            {selectedTracker && (
              <div className="lg:col-span-4 d360-card p-5 flex flex-col justify-between gap-4">
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-muted-grey">Selected Denture Tag</span>
                    <StatusBadge status={selectedTracker.connection_status} dot />
                  </div>

                  <div className="d360-hero-surface rounded-2xl p-4 text-white flex items-center gap-3.5">
                    <span className="w-11 h-11 rounded-xl bg-white/15 border border-white/20 flex items-center justify-center shrink-0">
                      <Radio className="w-5 h-5 text-light-mint" />
                    </span>
                    <div className="min-w-0">
                      <p className="font-mono text-base font-bold tracking-tight truncate">{selectedTracker.tag_uid}</p>
                      <p className="text-xs text-light-mint/90 truncate">{selectedTracker.denture_label}</p>
                    </div>
                  </div>

                  <dl className="space-y-3 text-sm pt-1">
                    <div className="flex items-start justify-between gap-3 py-2 border-b border-[#F0ECE3]">
                      <dt className="text-xs text-muted-grey inline-flex items-center gap-1.5 shrink-0">
                        <MapPin className="w-3.5 h-3.5 text-deep-teal" /> Current Zone
                      </dt>
                      <dd className="text-right font-semibold text-charcoal">
                        {selectedTracker.last_detected_location || 'Awaiting detection'}
                      </dd>
                    </div>
                    <div className="flex items-start justify-between gap-3 py-2 border-b border-[#F0ECE3]">
                      <dt className="text-xs text-muted-grey inline-flex items-center gap-1.5 shrink-0">
                        <Clock className="w-3.5 h-3.5 text-deep-teal" /> Last Seen
                      </dt>
                      <dd className="text-right font-medium text-charcoal tabular-nums text-xs">
                        {formatDateTime(selectedTracker.last_detected_at)}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-3 py-1">
                      <dt className="text-xs text-muted-grey">Signal Strength</dt>
                      <dd className="font-mono font-bold text-deep-teal text-xs tabular-nums">
                        {latestDet?.signal_strength_rssi != null ? `${latestDet.signal_strength_rssi} dBm` : '—'}
                      </dd>
                    </div>
                  </dl>
                </div>

                <div className="flex items-center justify-between gap-2 pt-3 border-t border-warm-border">
                  <span className="inline-flex items-center gap-1.5 text-[11px] text-muted-grey">
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald shrink-0" />
                    {selectedTracker.data_source_label}
                  </span>
                  <button
                    type="button"
                    onClick={loadData}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-deep-teal hover:underline"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    Refresh
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Bottom Simulator + Detection History Table */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            <div className="lg:col-span-5 space-y-5">
              {selectedTracker && (
                <form onSubmit={simulateDetection} className="d360-card p-5 space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <h4 className="font-display text-base font-bold text-charcoal flex items-center gap-2">
                      <Activity className="w-4 h-4 text-deep-teal" />
                      Simulate Proximity Detection
                    </h4>
                    <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-[#FBF3E4] border border-[#EBD8B4] text-[#7D5210]">
                      Phase 1 Test
                    </span>
                  </div>

                  <div>
                    <label htmlFor="sim-reader" className="block text-xs font-semibold text-charcoal mb-1.5">
                      Stationary RFID reader
                    </label>
                    <select
                      id="sim-reader"
                      value={simReader}
                      onChange={(e) => setSimReader(e.target.value)}
                      className="d360-input h-11"
                    >
                      {readers.map((r) => (
                        <option key={r.id} value={r.reader_code}>
                          {r.name} ({r.location_label})
                        </option>
                      ))}
                    </select>
                  </div>

                  <fieldset>
                    <legend className="text-xs font-semibold text-charcoal mb-1.5">Proximity reading</legend>
                    <div className="grid grid-cols-3 gap-2">
                      {(
                        [
                          ['immediate', 'Immediate'],
                          ['near', 'Near'],
                          ['out_of_range', 'Out of range'],
                        ] as const
                      ).map(([val, lbl]) => (
                        <button
                          key={val}
                          type="button"
                          onClick={() => setSimZone(val)}
                          className={`py-2.5 px-2 rounded-xl border text-xs font-semibold transition ${
                            simZone === val
                              ? val === 'out_of_range'
                                ? 'bg-[#FCEEEC] border-[#D68D84] text-[#8E352A]'
                                : val === 'near'
                                ? 'bg-[#FBF3E4] border-[#D9B166] text-[#7A4E0D]'
                                : 'bg-light-mint border-deep-teal text-deep-teal'
                              : 'bg-warm-ivory border-warm-border text-charcoal hover:bg-soft-cream'
                          }`}
                        >
                          {lbl}
                        </button>
                      ))}
                    </div>
                  </fieldset>

                  <div>
                    <label htmlFor="sim-notes" className="block text-xs font-semibold text-charcoal mb-1.5">
                      Event note
                    </label>
                    <input
                      id="sim-notes"
                      type="text"
                      value={simNotes}
                      onChange={(e) => setSimNotes(e.target.value)}
                      className="d360-input h-11"
                    />
                  </div>

                  <button type="submit" className="d360-btn-primary w-full h-11 text-sm">
                    <Radio className="w-4 h-4" />
                    Trigger Simulated Event
                  </button>
                </form>
              )}

              {allowRegister && untaggedDentures.length > 0 && (
                <form onSubmit={registerTag} className="d360-card p-5 space-y-3">
                  <h4 className="font-display text-sm font-bold text-charcoal flex items-center gap-2">
                    <Plus className="w-4 h-4 text-deep-teal" />
                    Pair New Simulated Tag
                  </h4>
                  <select
                    id="tag-denture"
                    required
                    aria-label="Select denture to pair"
                    value={regDentureId}
                    onChange={(e) => setRegDentureId(e.target.value)}
                    className="d360-input h-10"
                  >
                    <option value="">Select denture…</option>
                    {untaggedDentures.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.label} ({d.denture_code})
                      </option>
                    ))}
                  </select>
                  <div className="grid grid-cols-2 gap-2.5">
                    <input
                      id="tag-uid"
                      type="text"
                      required
                      placeholder="SIM-TAG-104"
                      aria-label="Demo tag UID"
                      value={regTagUid}
                      onChange={(e) => setRegTagUid(e.target.value)}
                      className="d360-input h-10 font-mono text-xs"
                    />
                    <input
                      id="tag-label"
                      type="text"
                      required
                      placeholder="Upper Tag"
                      aria-label="Friendly tag label"
                      value={regLabel}
                      onChange={(e) => setRegLabel(e.target.value)}
                      className="d360-input h-10"
                    />
                  </div>
                  <button type="submit" className="d360-btn-mint w-full h-10 text-xs">
                    Register RFID Tag
                  </button>
                </form>
              )}
            </div>

            <div className="lg:col-span-7 space-y-4">
              <div className="d360-card overflow-hidden">
                <div className="px-5 py-4 border-b border-warm-border flex items-center justify-between gap-2">
                  <div>
                    <h3 className="font-display text-base font-bold text-charcoal">
                      Proximity Detection History
                    </h3>
                    <p className="text-xs text-muted-grey mt-0.5">
                      {selectedTracker ? `Latest zone events for ${selectedTracker.tag_uid}` : 'All logged detections'}
                    </p>
                  </div>
                </div>
                <div tabIndex={0} role="region" aria-label="RFID detection history" className="dcc-table-region border-0 rounded-none">
                  <table className="dcc-table">
                    <thead>
                      <tr>
                        <th scope="col">Timestamp</th>
                        <th scope="col">Reader Zone</th>
                        <th scope="col">Proximity</th>
                        <th scope="col">Signal</th>
                        <th scope="col">Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="text-center text-muted-grey py-8">
                            No detections logged yet.
                          </td>
                        </tr>
                      ) : (
                        history.map((d) => (
                          <tr key={d.id}>
                            <td className="tabular-nums whitespace-nowrap text-xs">{formatDateTime(d.detected_at)}</td>
                            <td>
                              <div className="font-semibold text-charcoal text-sm">{d.reported_location}</div>
                              <div className="text-xs text-muted-grey">{d.reader_name}</div>
                            </td>
                            <td>
                              <StatusBadge status={d.proximity_zone} dot />
                              {d.alert_generated && (
                                <span className="ml-1.5 text-[11px] font-semibold text-[#8E352A]">Alert sent</span>
                              )}
                            </td>
                            <td className="tabular-nums font-mono text-xs text-charcoal whitespace-nowrap">
                              {d.signal_strength_rssi ?? '—'} dBm
                            </td>
                            <td className="whitespace-nowrap">
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#FBF3E4] border border-[#EBD8B4] text-[#7D5210] whitespace-nowrap">
                                {d.is_simulated ? 'SIM · Phase 1' : d.data_source}
                              </span>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="rounded-[18px] bg-light-mint/75 border border-mint-border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span className="w-10 h-10 rounded-xl bg-deep-teal text-white flex items-center justify-center shrink-0">
                    <Cpu className="w-5 h-5" />
                  </span>
                  <div className="text-xs text-charcoal/90 leading-relaxed">
                    <strong className="font-bold text-charcoal block mb-0.5">Phase 2 Hardware Architecture</strong>
                    Passive encapsulated RFID tag → Stationary reader → ESP32 gateway → FastAPI{' '}
                    <code className="font-mono text-[11px] bg-white/80 px-1.5 py-0.5 rounded">POST /api/v1/trackers/detections</code>.
                    Swap <code className="font-mono text-[11px]">RFID_ADAPTER_MODE=esp32_http</code> with zero UI rewrites.
                  </div>
                </div>
                <span className="inline-flex items-center px-3 py-1 rounded-full bg-white border border-mint-border text-xs font-bold text-deep-teal shrink-0">
                  ESP32 Ready
                </span>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
