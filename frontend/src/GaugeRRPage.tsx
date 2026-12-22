import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts';
import { AlertTriangle, BarChart3, CheckCircle2, Microscope, RefreshCw, Users } from 'lucide-react';
import { api, type GaugeRRAnalysis, type GaugeRRStudySummary } from './api';

const fmt = (value: number | null | undefined, digits = 3) =>
  value == null || !Number.isFinite(value) ? '—' : value.toFixed(digits);
const percent = (value: number | null | undefined, digits = 2) =>
  value == null || !Number.isFinite(value) ? '—' : `${value.toFixed(digits)}%`;
const COLORS = ['#3478d4', '#7aa6d9', '#b7c8de', '#39a67b'];

function StatCard({ label, value, detail, tone = 'blue' }: {
  label: string; value: string; detail: string; tone?: 'blue' | 'green' | 'amber' | 'slate';
}) {
  return <article className={`grr-stat-card ${tone}`}>
    <span>{label}</span><strong>{value}</strong><small>{detail}</small>
  </article>;
}

function PanelTitle({ eyebrow, title, detail }: { eyebrow: string; title: string; detail?: string }) {
  return <div className="grr-panel-title"><div><span>{eyebrow}</span><h2>{title}</h2>{detail && <p>{detail}</p>}</div></div>;
}

export default function GaugeRRPage() {
  const [studies, setStudies] = useState<GaugeRRStudySummary[]>([]);
  const [studyId, setStudyId] = useState('GRR-DEMO-001');
  const [analysis, setAnalysis] = useState<GaugeRRAnalysis | null>(null);
  const [loadingStudies, setLoadingStudies] = useState(true);
  const [loadingAnalysis, setLoadingAnalysis] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const loadStudies = useCallback(async () => {
    setLoadingStudies(true);
    setError('');
    try {
      const rows = await api.gaugeRRStudies();
      setStudies(rows);
      if (rows.length && !rows.some((row) => row.study_id === studyId)) {
        setStudyId(rows[0].study_id);
      }
      if (!rows.length) setAnalysis(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load Gauge R&R studies.');
    } finally {
      setLoadingStudies(false);
    }
  }, [studyId]);

  useEffect(() => { void loadStudies(); }, []);

  useEffect(() => {
    if (!studyId || loadingStudies || !studies.some((study) => study.study_id === studyId)) return;
    let current = true;
    setLoadingAnalysis(true);
    setAnalysis(null);
    setError('');
    api.gaugeRRAnalysis(studyId)
      .then((result) => { if (current) { setAnalysis(result); setLastUpdated(new Date()); } })
      .catch((err: unknown) => { if (current) setError(err instanceof Error ? err.message : 'Unable to calculate Gauge R&R.'); })
      .finally(() => { if (current) setLoadingAnalysis(false); });
    return () => { current = false; };
  }, [studyId, loadingStudies, studies]);

  const refresh = async () => {
    setRefreshing(true);
    await loadStudies();
    setRefreshing(false);
  };

  const varianceData = useMemo(() => {
    if (!analysis) return [];
    const components = analysis.variance_components;
    return [
      { name: 'Repeatability', value: components.repeatability.percent_contribution },
      { name: 'Operator', value: components.operator.percent_contribution },
      { name: 'Part × operator', value: components.part_operator_interaction.percent_contribution },
      { name: 'Part-to-part', value: components.part_to_part.percent_contribution },
    ];
  }, [analysis]);

  const operatorData = useMemo(() => (analysis?.operator_means ?? []).map((item) => ({
    operator: item.operator_id ?? 'Unknown', mean: item.mean,
  })), [analysis]);

  const partData = useMemo(() => (analysis?.part_means ?? []).map((item) => ({
    part: item.part_id ?? 'Unknown', mean: item.mean,
  })), [analysis]);

  const anovaRows = analysis ? [
    { name: 'Part', ...analysis.anova.part },
    { name: 'Operator', ...analysis.anova.operator },
    { name: 'Part × operator', ...analysis.anova.part_operator_interaction },
    { name: 'Repeatability (error)', ...analysis.anova.repeatability },
  ] : [];

  const key = analysis?.key_results;
  const componentRows = analysis ? [
    ['Repeatability', analysis.variance_components.repeatability],
    ['Operator', analysis.variance_components.operator],
    ['Part × operator', analysis.variance_components.part_operator_interaction],
    ['Reproducibility (combined)', analysis.variance_components.reproducibility],
    ['Total Gauge R&R', analysis.variance_components.total_gauge_rr],
    ['Part-to-part', analysis.variance_components.part_to_part],
    ['Total variation', analysis.variance_components.total_variation],
  ] as const : [];

  return <>
    <header className="topbar grr-topbar">
      <div><div className="breadcrumb">Workspace <span>/</span> Measurement system analysis</div><div className="page-title">Gauge R&amp;R study</div></div>
      <div className="topbar-actions"><span className="environment-tag"><span className="online-dot" />LOCAL ENVIRONMENT</span><button className="icon-button" aria-label="Refresh Gauge R&R data" onClick={() => void refresh()} disabled={refreshing}><RefreshCw size={16} className={refreshing ? 'spin' : ''} /></button><div className="avatar">A</div></div>
    </header>

    <section className="grr-hero">
      <div><div className="eyebrow">MEASUREMENT SYSTEM ANALYSIS · CROSSED ANOVA</div><h1>Trust the measurement.<br /><em>Understand the variation.</em></h1><p>Separate equipment repeatability, operator reproducibility, and part-to-part variation.</p></div>
      <div className="grr-hero-controls"><label>GAUGE R&amp;R STUDY<select value={studyId} onChange={(event) => setStudyId(event.target.value)} disabled={!studies.length}>{studies.map((study) => <option key={study.study_id} value={study.study_id}>{study.study_id}</option>)}</select></label><span className="grr-updated">{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : 'Awaiting study data'}</span></div>
    </section>

    {error && <div className="grr-error"><AlertTriangle size={17} /><div><strong>Gauge R&amp;R data unavailable</strong><span>{error}</span><small>Check that the v0.4.0 Gauge R&amp;R backend patch is installed and the FastAPI server is running.</small></div><button onClick={() => void refresh()}>Retry</button></div>}

    {loadingStudies && <div className="grr-empty panel">Loading Gauge R&amp;R studies from the API…</div>}
    {!loadingStudies && !studies.length && !error && <div className="grr-empty panel"><Microscope size={26} /><strong>No Gauge R&amp;R studies found</strong><span>Upload a crossed study CSV through POST /api/gauge-rr/studies/ingest, then refresh this page.</span></div>}

    {analysis && <>
      <section className="grr-study-strip panel">
        <div className="grr-study-icon"><Microscope size={19} /></div>
        <div className="grr-study-meta"><strong>{analysis.station_id} <span>·</span> {analysis.instrument_id}</strong><small>{analysis.metric_name.replace(/_/g, ' ')} · {analysis.study_design.replace(/_/g, ' ')}</small></div>
        <div className="grr-study-facts"><span><strong>{analysis.measurement_count}</strong> readings</span><span><strong>{analysis.part_count}</strong> parts</span><span><strong>{analysis.operator_count}</strong> operators</span><span><strong>{analysis.trials_per_part_operator}</strong> trials / pair</span></div>
      </section>

      <section className="grr-stat-grid">
        <StatCard label="TOTAL GAUGE R&R · STUDY VARIATION" value={percent(key?.total_gauge_rr_percent_study_variation)} detail="Six-sigma Gauge R&R / total study variation" tone="amber" />
        <StatCard label="GAUGE R&R · % TOLERANCE" value={percent(key?.total_gauge_rr_percent_tolerance)} detail={`Tolerance ${fmt(analysis.specification.tolerance, 2)} ${analysis.unit}`} tone="green" />
        <StatCard label="GAUGE R&R · VARIANCE CONTRIBUTION" value={percent(key?.total_gauge_rr_percent_contribution)} detail="Share of total observed variance" tone="blue" />
        <StatCard label="NUMBER OF DISTINCT CATEGORIES" value={key?.number_of_distinct_categories == null ? '—' : String(key.number_of_distinct_categories)} detail="Estimated measurement discrimination" tone="slate" />
      </section>

      <section className="grr-chart-grid">
        <article className="panel grr-panel">
          <PanelTitle eyebrow="VARIANCE DECOMPOSITION" title="Where does variation come from?" detail="Percentage contribution to total observed variance. Reproducibility is shown as operator and interaction components to avoid double-counting." />
          <div className="grr-donut-layout">
            <div className="grr-donut-wrap"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={varianceData} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="83%" paddingAngle={2}>{varianceData.map((item, index) => <Cell key={item.name} fill={COLORS[index % COLORS.length]} />)}</Pie><Tooltip formatter={(value) => percent(Number(value), 3)} /></PieChart></ResponsiveContainer><div className="grr-donut-center"><strong>{percent(key?.total_gauge_rr_percent_contribution, 2)}</strong><span>Gauge R&amp;R</span></div></div>
            <div className="grr-legend-list">{varianceData.map((item, index) => <div key={item.name}><i style={{ background: COLORS[index % COLORS.length] }} /><span>{item.name}</span><strong>{percent(item.value, 3)}</strong></div>)}</div>
          </div>
        </article>

        <article className="panel grr-panel">
          <PanelTitle eyebrow="OPERATOR REPRODUCIBILITY" title="Operator mean comparison" detail={`Grand mean ${fmt(analysis.grand_mean, 4)} ${analysis.unit}. Small differences can indicate operator-related variation.`} />
          <div className="grr-chart-area"><ResponsiveContainer width="100%" height="100%"><BarChart data={operatorData} margin={{ top: 10, right: 12, left: -15, bottom: 4 }}><CartesianGrid stroke="#e9edf3" strokeDasharray="3 5" vertical={false} /><XAxis dataKey="operator" tick={{ fill: '#8190a2', fontSize: 10 }} axisLine={false} tickLine={false} /><YAxis domain={['auto', 'auto']} tick={{ fill: '#8190a2', fontSize: 10 }} axisLine={false} tickLine={false} /><Tooltip formatter={(value) => [`${fmt(Number(value), 4)} ${analysis.unit}`, 'Operator mean']} /><Bar dataKey="mean" fill="#6e9bd0" radius={[5, 5, 0, 0]} maxBarSize={48} /></BarChart></ResponsiveContainer></div>
        </article>

        <article className="panel grr-panel grr-wide-panel">
          <PanelTitle eyebrow="PART-TO-PART VARIATION" title="Part mean profile" detail="Average measurement by part across operators and repeated trials." />
          <div className="grr-part-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={partData} margin={{ top: 10, right: 15, left: -14, bottom: 5 }}><CartesianGrid stroke="#e9edf3" strokeDasharray="3 5" vertical={false} /><XAxis dataKey="part" tick={{ fill: '#8190a2', fontSize: 9 }} axisLine={false} tickLine={false} interval={0} /><YAxis domain={['auto', 'auto']} tick={{ fill: '#8190a2', fontSize: 10 }} axisLine={false} tickLine={false} /><Tooltip formatter={(value) => [`${fmt(Number(value), 4)} ${analysis.unit}`, 'Part mean']} /><Bar dataKey="mean" fill="#3b9c7b" radius={[4, 4, 0, 0]} maxBarSize={42} /></BarChart></ResponsiveContainer></div>
        </article>
      </section>

      <section className="panel grr-table-panel">
        <PanelTitle eyebrow="ANOVA VARIANCE COMPONENTS" title="Measurement variation breakdown" detail="Variance components estimated by the crossed two-way random-effects ANOVA method." />
        <div className="grr-table-scroll"><table><thead><tr><th>COMPONENT</th><th>STD. DEVIATION</th><th>% CONTRIBUTION</th><th>% STUDY VARIATION</th><th>% TOLERANCE</th></tr></thead><tbody>{componentRows.map(([name, component]) => <tr key={name}><td><strong>{name}</strong></td><td>{fmt(component.standard_deviation, 5)}</td><td>{percent(component.percent_contribution, 3)}</td><td>{percent(component.percent_study_variation, 3)}</td><td>{percent(component.percent_tolerance, 3)}</td></tr>)}</tbody></table></div>
      </section>

      <section className="panel grr-table-panel">
        <PanelTitle eyebrow="ANALYSIS OF VARIANCE" title="Crossed ANOVA summary" detail="Degrees of freedom, sum of squares, and mean squares for each study factor." />
        <div className="grr-table-scroll"><table><thead><tr><th>FACTOR</th><th>DEGREES OF FREEDOM</th><th>SUM OF SQUARES</th><th>MEAN SQUARE</th></tr></thead><tbody>{anovaRows.map((row) => <tr key={row.name}><td><strong>{row.name}</strong></td><td>{row.df}</td><td>{fmt(row.sum_squares, 6)}</td><td>{fmt(row.mean_square, 6)}</td></tr>)}</tbody></table></div>
      </section>

      <section className="grr-notes-grid">
        <article className="grr-note-card"><div className="grr-note-icon"><Users size={17} /></div><div><strong>Repeatability vs. reproducibility</strong><p>Repeatability reflects within-cell measurement variation. Reproducibility combines operator and part–operator interaction variance.</p></div></article>
        <article className="grr-note-card"><div className="grr-note-icon"><BarChart3 size={17} /></div><div><strong>How to read this result</strong><p>Gauge R&amp;R is {percent(key?.total_gauge_rr_percent_study_variation)} of study variation and {percent(key?.total_gauge_rr_percent_tolerance)} of specification tolerance. Evaluate against criteria appropriate to the measurement process.</p></div></article>
      </section>
      <div className="grr-method-note"><CheckCircle2 size={15} /><span>{analysis.method_note}</span></div>
      <footer className="page-footer"><span>OPTITRACK · MEASUREMENT SYSTEM ANALYSIS</span><span>{analysis.data_notice}</span></footer>
    </>}

    {loadingAnalysis && <div className="grr-loading panel">Calculating crossed Gauge R&amp;R analysis…</div>}
    {!analysis && !loadingAnalysis && !loadingStudies && !error && studies.length > 0 && <div className="grr-empty panel">Select a study to load its analysis.</div>}
  </>;
}
