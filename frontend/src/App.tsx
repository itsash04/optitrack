import { lazy, Suspense, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowUpRight, Bell, CheckCircle2,
  ArrowLeftRight, CalendarDays, ChevronDown, CircleHelp, Database, Gauge, Layers3, RefreshCw, ScanLine,
  Server, ShieldCheck, SlidersHorizontal, TrendingUp, XCircle, Microscope,
} from 'lucide-react';
import {
  CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts';
import { api, type Capability, type ControlChart, type Drift, type Measurement, type Station, type Summary } from './api';
const GaugeRRPage = lazy(() => import('./GaugeRRPage'));
const StationComparisonPage = lazy(() => import('./StationComparisonPage'));
const CalibrationPage = lazy(() => import('./CalibrationPage'));
const DataQualityPage = lazy(() => import('./DataQualityPage'));

const DEFAULT_METRIC = 'optical_alignment';
const fmt = (value: number | undefined, digits = 3) => value == null || !Number.isFinite(value) ? '—' : value.toFixed(digits);
const pct = (value: number | undefined) => value == null || !Number.isFinite(value) ? '—' : `${(value * 100).toFixed(1)}%`;
const timeLabel = (value?: string) => value ? new Date(value).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—';

function StatusPill({ tone, children }: { tone: 'good' | 'warn' | 'bad' | 'neutral'; children: ReactNode }) {
  return <span className={`pill ${tone}`}><span className="pill-dot" />{children}</span>;
}

function MetricCard({ label, value, detail, icon: Icon, tone = 'neutral' }: {
  label: string; value: string; detail: string; icon: typeof Activity; tone?: 'neutral' | 'good' | 'warn' | 'bad';
}) {
  return <article className="metric-card">
    <div className="metric-top"><span>{label}</span><span className={`metric-icon ${tone}`}><Icon size={17} /></span></div>
    <div className="metric-value">{value}</div>
    <div className="metric-detail">{detail}</div>
  </article>;
}

function SectionHeading({ eyebrow, title, aside }: { eyebrow: string; title: string; aside?: ReactNode }) {
  return <div className="section-heading"><div><div className="eyebrow">{eyebrow}</div><h2>{title}</h2></div>{aside}</div>;
}

export default function App() {
  const [activeView, setActiveView] = useState<'overview' | 'gauge-rr' | 'station-comparison' | 'calibration' | 'data-quality'>('overview');
  const [summary, setSummary] = useState<Summary | null>(null);
  const [stations, setStations] = useState<Station[]>([]);
  const [measurements, setMeasurements] = useState<Measurement[]>([]);
  const [stationId, setStationId] = useState('OPT-03');
  const [metric, setMetric] = useState(DEFAULT_METRIC);
  const [chart, setChart] = useState<ControlChart | null>(null);
  const [capability, setCapability] = useState<Capability | null>(null);
  const [drift, setDrift] = useState<Drift | null>(null);
  const [stationCapabilities, setStationCapabilities] = useState<Capability[]>([]);
  const [busy, setBusy] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const loadDashboard = useCallback(async (showRefresh = false) => {
    showRefresh ? setRefreshing(true) : setBusy(true);
    setError('');
    try {
      const [summaryData, stationData, measurementData] = await Promise.all([
        api.summary(), api.stations(), api.measurements(12),
      ]);
      setSummary(summaryData);
      setStations(stationData);
      setMeasurements(measurementData);
      const selected = stationData.some((s) => s.station_id === stationId) ? stationId : (stationData[0]?.station_id || 'OPT-03');
      setStationId(selected);
      const [chartData, capabilityData, driftData, allCapabilities] = await Promise.all([
        api.controlChart(selected, metric), api.capability(selected, metric), api.drift(selected, metric),
        Promise.all(stationData.map((s) => api.capability(s.station_id, metric).catch(() => null))),
      ]);
      setChart(chartData);
      setCapability(capabilityData);
      setDrift(driftData);
      setStationCapabilities(allCapabilities.filter((x): x is Capability => x !== null));
      setLastUpdated(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load the OptiTrack API.');
    } finally {
      setBusy(false);
      setRefreshing(false);
    }
  }, [stationId, metric]);

  const loadStationAnalytics = useCallback(async () => {
    try {
      const [chartData, capabilityData, driftData] = await Promise.all([
        api.controlChart(stationId, metric), api.capability(stationId, metric), api.drift(stationId, metric),
      ]);
      setChart(chartData);
      setCapability(capabilityData);
      setDrift(driftData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load station analytics.');
    }
  }, [stationId, metric]);

  useEffect(() => { void loadDashboard(); }, []); // initial data load
  useEffect(() => { if (!busy && stations.length) void loadStationAnalytics(); }, [stationId, metric]);

  const stationCount = summary?.station_count ?? stations.length;
  const pointData = useMemo(() => (chart?.points || []).map((point, index) => {
    const rawValue = Number(point.measured_value ?? point.value ?? point.y);
    return {
      index: index + 1,
      label: point.timestamp ? new Date(point.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : `${index + 1}`,
      value: Number.isFinite(rawValue) ? rawValue : null,
      ucl: chart?.individuals?.ucl,
      center: chart?.individuals?.center_line,
      lcl: chart?.individuals?.lcl,
    };
  }), [chart]);

  const signalCount = chart?.individuals?.out_of_control_count ?? 0;
  const mrSignalCount = chart?.moving_range?.out_of_control_count ?? 0;
  const currentDrift = Boolean(drift?.drift_detected);
  const outOfSpecRate = summary?.out_of_spec_rate;
  const backendReady = !error;
  const goToOverviewSection = (sectionId: string) => {
    setActiveView('overview');
    window.setTimeout(() => document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 0);
  };

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><ScanLine size={20} /></div><div><strong>OptiTrack</strong><span>MEASUREMENT INTELLIGENCE</span></div></div>
      <div className="workspace-label">WORKSPACE</div>
      <nav className="nav-list">
        <a className={`nav-item ${activeView === 'overview' ? 'active' : ''}`} href="#overview" onClick={(event) => { event.preventDefault(); goToOverviewSection('overview'); }}><Layers3 size={17} />Overview</a>
        <a className="nav-item" href="#stations" onClick={(event) => { event.preventDefault(); goToOverviewSection('stations'); }}><Database size={17} />Stations</a>
        <a className="nav-item" href="#analytics" onClick={(event) => { event.preventDefault(); goToOverviewSection('analytics'); }}><Activity size={17} />Analytics</a>
        <a className="nav-item" href="#measurements" onClick={(event) => { event.preventDefault(); goToOverviewSection('measurements'); }}><SlidersHorizontal size={17} />Measurements</a>
        <button type="button" className={`nav-item nav-button ${activeView === 'gauge-rr' ? 'active' : ''}`} onClick={() => setActiveView('gauge-rr')}><Microscope size={17} />Gauge R&amp;R</button>
        <button type="button" className={`nav-item nav-button ${activeView === 'station-comparison' ? 'active' : ''}`} onClick={() => setActiveView('station-comparison')}><ArrowLeftRight size={17} />Station comparison</button>
        <button type="button" className={`nav-item nav-button ${activeView === 'calibration' ? 'active' : ''}`} onClick={() => setActiveView('calibration')}><CalendarDays size={17} />Calibration</button>
        <button type="button" className={`nav-item nav-button ${activeView === 'data-quality' ? 'active' : ''}`} onClick={() => setActiveView('data-quality')}><ShieldCheck size={17} />Data quality &amp; alerts</button>
      </nav>
      <div className="sidebar-spacer" />
      <div className="side-status"><div className="side-status-top"><span className="online-dot" />API CONNECTION</div><strong>{busy ? 'Connecting…' : backendReady ? 'Connected' : 'Unavailable'}</strong><span>localhost:8000</span></div>
      <div className="sidebar-footer">OPTITRACK · DEMO ENVIRONMENT<br />Synthetic measurement data</div>
    </aside>

    <main className={`main-content ${activeView !== 'overview' ? 'gauge-rr-main' : ''}`} id="overview">
      {activeView !== 'overview' ? <Suspense fallback={<div role="status" style={{ padding: 32 }}>Loading workspace…</div>}>{activeView === 'gauge-rr' ? <GaugeRRPage /> : activeView === 'station-comparison' ? <StationComparisonPage /> : activeView === 'calibration' ? <CalibrationPage /> : <DataQualityPage />}</Suspense> : <>
      <header className="topbar">
        <div><div className="breadcrumb">Workspace <span>/</span> Overview</div><div className="page-title">Measurement overview</div></div>
        <div className="topbar-actions"><span className="environment-tag"><span className="online-dot" />LOCAL ENVIRONMENT</span><button className="icon-button" aria-label="Refresh dashboard" onClick={() => void loadDashboard(true)} disabled={refreshing}><RefreshCw size={16} className={refreshing ? 'spin' : ''} /></button><div className="avatar">A</div></div>
      </header>

      {error && <div className="error-banner"><AlertTriangle size={17} /><div><strong>Could not load dashboard data</strong><span>{error}</span><span>Confirm the FastAPI server is running at {import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'}.</span></div><button onClick={() => void loadDashboard(true)}>Retry</button></div>}

      <section className="intro-row">
        <div><div className="eyebrow">OPTICAL TEST DATA · LIVE WORKSPACE</div><h1>Know your process.<br /><em>Before it drifts.</em></h1><p>Monitor measurement quality, station behavior, and process capability in one place.</p></div>
        <div className="intro-meta"><span className="demo-label"><ShieldCheck size={14} /> SIMULATED DATASET</span><span>Last updated {lastUpdated ? lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—'}</span></div>
      </section>

      <section className="metric-grid">
        <MetricCard label="TOTAL MEASUREMENTS" value={summary?.total_measurements?.toLocaleString() ?? '—'} detail="Records stored in PostgreSQL" icon={Database} />
        <MetricCard label="ACTIVE STATIONS" value={String(stationCount || '—')} detail={`${summary?.metric_count ?? '—'} tracked measurement metric`} icon={Server} />
        <MetricCard label="OUT OF SPEC" value={summary ? pct(outOfSpecRate) : '—'} detail={`${summary?.out_of_spec_count ?? '—'} measurements beyond specification`} icon={AlertTriangle} tone={(summary?.out_of_spec_count ?? 0) > 0 ? 'warn' : 'good'} />
        <MetricCard label="AVERAGE VALUE" value={summary?.average_measured_value != null ? `${fmt(summary.average_measured_value, 2)} µm` : '—'} detail="Across all ingested stations" icon={Gauge} />
      </section>

      <section className="panel filter-panel">
        <div className="filter-title"><div className="filter-icon"><SlidersHorizontal size={17} /></div><div><strong>Analytics scope</strong><span>Choose a station to inspect its measurement behavior</span></div></div>
        <div className="filter-controls"><label>STATION<select value={stationId} onChange={(e) => setStationId(e.target.value)}>{stations.map((s) => <option key={s.station_id} value={s.station_id}>{s.station_id}</option>)}</select></label><label>METRIC<select value={metric} onChange={(e) => setMetric(e.target.value)}><option value="optical_alignment">Optical alignment</option></select></label></div>
      </section>

      <section className="content-grid" id="analytics">
        <article className="panel chart-panel">
          <SectionHeading eyebrow="PROCESS BEHAVIOR" title="Individuals control chart" aside={<span className="chart-legend"><i className="legend-dot value" /> Measurement <i className="legend-line" /> Control limits</span>} />
          <div className="chart-summary"><strong>{stationId}</strong><span>{chart?.measurement_count ?? '—'} observations · I-chart</span><StatusPill tone={signalCount > 0 ? 'warn' : 'good'}>{signalCount > 0 ? `${signalCount} control signal${signalCount === 1 ? '' : 's'}` : 'No I-chart signals'}</StatusPill></div>
          <div className="chart-wrap">
            {pointData.length ? <ResponsiveContainer width="100%" height="100%"><LineChart data={pointData} margin={{ top: 10, right: 14, left: -16, bottom: 4 }}>
              <CartesianGrid stroke="#e9edf3" strokeDasharray="3 5" vertical={false} />
              <XAxis dataKey="index" tick={{ fill: '#8b95a5', fontSize: 10 }} axisLine={false} tickLine={false} tickMargin={9} />
              <YAxis domain={['auto', 'auto']} tick={{ fill: '#8b95a5', fontSize: 10 }} axisLine={false} tickLine={false} tickMargin={8} />
              <Tooltip contentStyle={{ border: '1px solid #e5eaf1', borderRadius: 10, fontSize: 12 }} labelFormatter={(v) => `Observation ${v}`} formatter={(v: string | number, name: string | number) => [`${Number(v).toFixed(3)} µm`, String(name)]} />
              {chart?.individuals?.ucl != null && <ReferenceLine y={chart.individuals.ucl} stroke="#dc7777" strokeDasharray="5 4" label={{ value: 'UCL', fill: '#c46a6a', fontSize: 10, position: 'insideTopRight' }} />}
              {chart?.individuals?.center_line != null && <ReferenceLine y={chart.individuals.center_line} stroke="#7d8ca3" strokeDasharray="4 4" label={{ value: 'CL', fill: '#7d8ca3', fontSize: 10, position: 'insideTopRight' }} />}
              {chart?.individuals?.lcl != null && <ReferenceLine y={chart.individuals.lcl} stroke="#dc7777" strokeDasharray="5 4" label={{ value: 'LCL', fill: '#c46a6a', fontSize: 10, position: 'insideBottomRight' }} />}
              <Line type="monotone" dataKey="value" name="Measurement" stroke="#3478d4" strokeWidth={2} dot={false} activeDot={{ r: 4, strokeWidth: 0 }} connectNulls />
            </LineChart></ResponsiveContainer> : <div className="empty-chart">{busy ? 'Loading measurement series…' : 'No chart points returned by the API.'}</div>}
          </div>
          <div className="chart-footer"><span>Control limits are estimated from the selected station's measurements.</span><span>Unit: µm</span></div>
        </article>

        <article className="panel capability-panel">
          <SectionHeading eyebrow="PROCESS PERFORMANCE" title="Capability snapshot" />
          <div className="cap-station"><span className="cap-station-icon"><Gauge size={17} /></span><div><strong>{stationId}</strong><span>Specification {fmt(capability?.specification?.lower, 1)} – {fmt(capability?.specification?.upper, 1)} µm</span></div></div>
          <div className="cap-grid">
            <div className="cap-value"><span>Cp</span><strong>{fmt(capability?.cp)}</strong><small>Potential capability</small></div>
            <div className="cap-value"><span>Cpk</span><strong>{fmt(capability?.cpk)}</strong><small>Within-process centered</small></div>
            <div className="cap-value"><span>Pp</span><strong>{fmt(capability?.pp)}</strong><small>Overall performance</small></div>
            <div className="cap-value"><span>Ppk</span><strong>{fmt(capability?.ppk)}</strong><small>Overall centered</small></div>
          </div>
          <div className="cap-bottom"><div><span>OUT OF SPEC</span><strong>{capability?.out_of_spec_count ?? '—'} <small>({pct(capability?.out_of_spec_rate)})</small></strong></div><StatusPill tone={signalCount > 0 || mrSignalCount > 0 ? 'warn' : 'good'}>{signalCount + mrSignalCount > 0 ? 'Signals detected' : 'No basic I-MR signals'}</StatusPill></div>
          <p className="subtle-note">Capability indices are descriptive; interpret them alongside process stability and distribution assumptions.</p>
        </article>
      </section>

      <section className="content-grid lower-grid" id="stations">
        <article className="panel drift-panel">
          <SectionHeading eyebrow="TREND MONITORING" title="Drift assessment" aside={<StatusPill tone={currentDrift ? 'bad' : 'good'}>{currentDrift ? 'Drift detected' : 'No drift indicated'}</StatusPill>} />
          <div className="drift-main"><div className={`drift-icon ${currentDrift ? 'bad' : 'good'}`}>{currentDrift ? <TrendingUp size={21} /> : <CheckCircle2 size={21} />}</div><div><strong>{currentDrift ? 'Trend exceeds configured thresholds' : 'No threshold breach detected'}</strong><span>{stationId} · {metric.replace(/_/g, ' ')}</span></div></div>
          <div className="drift-stats"><div><span>TREND SLOPE</span><strong>{fmt(drift?.slope_per_hour, 4)} <small>µm/hr</small></strong></div><div><span>R-SQUARED</span><strong>{fmt(drift?.r_squared, 3)}</strong></div><div><span>WINDOW SHIFT</span><strong>{fmt(drift?.late_minus_early_mean, 3)} <small>µm</small></strong></div></div>
          {drift?.method_note && <p className="subtle-note">{drift.method_note}</p>}
        </article>
        <article className="panel comparison-panel">
          <SectionHeading eyebrow="STATION MONITORING" title="Station comparison" />
          <div className="station-list">{stations.map((station) => {
            const cap = stationCapabilities.find((c) => c.station_id === station.station_id);
            const active = station.station_id === stationId;
            const bad = (cap?.out_of_spec_count ?? 0) > 0;
            return <button className={`station-row ${active ? 'selected' : ''}`} key={station.station_id} onClick={() => setStationId(station.station_id)}>
              <span className="station-symbol"><ScanLine size={17} /></span><span className="station-name"><strong>{station.station_id}</strong><small>{station.measurement_count ?? 0} measurements</small></span><span className="station-cap"><small>Cpk</small><strong>{fmt(cap?.cpk, 2)}</strong></span><StatusPill tone={bad ? 'bad' : 'good'}>{bad ? 'Out of spec' : 'In spec'}</StatusPill><ChevronDown size={14} className="station-arrow" />
            </button>;
          })}{!stations.length && <div className="empty-small">Station data will appear after the API connects.</div>}</div>
        </article>
      </section>

      <section className="panel measurements-panel" id="measurements">
        <SectionHeading eyebrow="LATEST INGESTION" title="Recent measurements" aside={<span className="table-count">Showing latest {measurements.length}</span>} />
        <div className="table-scroll"><table><thead><tr><th>STATION</th><th>METRIC</th><th>MEASURED VALUE</th><th>SPECIFICATION</th><th>TIME</th><th>STATUS</th></tr></thead><tbody>
          {measurements.map((item, index) => {
            const value = Number(item.measured_value ?? item.value);
            const outside = item.spec_lower != null && item.spec_upper != null && (value < item.spec_lower || value > item.spec_upper);
            return <tr key={item.id ?? item.measurement_id ?? index}><td><strong>{item.station_id ?? '—'}</strong></td><td>{(item.metric_name ?? '—').replace(/_/g, ' ')}</td><td className="table-number">{Number.isFinite(value) ? `${value.toFixed(3)} ${item.unit ?? ''}` : '—'}</td><td>{item.spec_lower ?? '—'} – {item.spec_upper ?? '—'} {item.unit ?? ''}</td><td>{timeLabel(item.timestamp)}</td><td><StatusPill tone={outside ? 'bad' : 'good'}>{outside ? 'Out of spec' : 'In spec'}</StatusPill></td></tr>;
          })}
          {!measurements.length && <tr><td colSpan={6} className="empty-table">No measurements available.</td></tr>}
        </tbody></table></div>
      </section>
      <footer className="page-footer"><span>OPTITRACK · 0.6.0</span><span><CircleHelp size={13} /> Demo measurements are synthetic and do not represent real instruments or production systems.</span></footer>
      </>}
    </main>
  </div>;
}
