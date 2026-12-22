import { useEffect, useMemo, useState } from 'react';
import {
  CartesianGrid, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis,
} from 'recharts';
import { Activity, AlertTriangle, ArrowLeftRight, RefreshCw, ShieldCheck } from 'lucide-react';
import { operationsApi, type StationComparisonStudy, type StationCorrelation } from './api';

const fmt = (value: number | null | undefined, digits = 3) => value == null || !Number.isFinite(value) ? '—' : value.toFixed(digits);
const signed = (value: number | null | undefined, digits = 3) => value == null || !Number.isFinite(value) ? '—' : `${value > 0 ? '+' : ''}${value.toFixed(digits)}`;

const paddedDomain = (values: number[], minimumPadding = 0.02): [number, number] => {
  const finite = values.filter((value) => Number.isFinite(value));
  if (!finite.length) return [0, 1];
  const min = Math.min(...finite);
  const max = Math.max(...finite);
  const span = max - min;
  const padding = Math.max(span * 0.12, minimumPadding);
  return [min - padding, max + padding];
};

function Stat({ label, value, detail, tone = 'blue' }: { label: string; value: string; detail: string; tone?: 'blue' | 'green' | 'amber' | 'slate' }) {
  return <article className={`op-stat-card ${tone}`}><span>{label}</span><strong>{value}</strong><small>{detail}</small></article>;
}

export default function StationComparisonPage() {
  const [studies, setStudies] = useState<StationComparisonStudy[]>([]);
  const [studyId, setStudyId] = useState('STATION-COMP-DEMO-001');
  const [reference, setReference] = useState('OPT-01');
  const [comparison, setComparison] = useState('OPT-03');
  const [metric, setMetric] = useState('optical_alignment');
  const [result, setResult] = useState<StationCorrelation | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    operationsApi.comparisonStudies()
      .then((items) => {
        if (!active) return;
        setStudies(items);
        if (items.length) {
          const selected = items.find((item) => item.study_id === studyId) ?? items[0];
          setStudyId(selected.study_id);
          setReference(selected.stations[0] ?? '');
          setComparison(selected.stations.find((station) => station !== (selected.stations[0] ?? '')) ?? '');
          setMetric(selected.metrics[0] ?? 'optical_alignment');
        }
      })
      .catch((err: unknown) => { if (active) setError(err instanceof Error ? err.message : 'Unable to load station comparison studies.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!studyId || !reference || !comparison || reference === comparison) return;
    let active = true;
    setResult(null);
    setError('');
    operationsApi.stationCorrelation(studyId, reference, comparison, metric)
      .then((data) => { if (active) setResult(data); })
      .catch((err: unknown) => { if (active) setError(err instanceof Error ? err.message : 'Unable to calculate station agreement.'); });
    return () => { active = false; };
  }, [studyId, reference, comparison, metric]);

  const selectedStudy = studies.find((item) => item.study_id === studyId);
  const scatterData = useMemo(() => result?.points ?? [], [result]);
  const stationValueDomain = useMemo(() => paddedDomain(
    scatterData.flatMap((point) => [point.reference_value, point.comparison_value]), 0.05,
  ), [scatterData]);
  const pairMeanDomain = useMemo(() => paddedDomain(scatterData.map((point) => point.pair_mean), 0.05), [scatterData]);
  const differenceDomain = useMemo(() => result ? paddedDomain([
    ...scatterData.map((point) => point.difference),
    result.agreement.lower_95_percent_limits_of_agreement,
    result.agreement.mean_bias,
    result.agreement.upper_95_percent_limits_of_agreement,
  ], 0.005) : [0, 1] as [number, number], [result, scatterData]);
  const refresh = async () => {
    setRefreshing(true);
    setError('');
    try {
      const items = await operationsApi.comparisonStudies();
      setStudies(items);
      if (items.length && !items.some((item) => item.study_id === studyId)) setStudyId(items[0].study_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to refresh study list.');
    } finally { setRefreshing(false); }
  };

  return <>
    <header className="topbar op-topbar"><div><div className="breadcrumb">Workspace <span>/</span> Station comparison</div><div className="page-title">Station correlation &amp; agreement</div></div><div className="topbar-actions"><span className="environment-tag"><span className="online-dot" />LOCAL ENVIRONMENT</span><button className="icon-button" aria-label="Refresh station studies" onClick={() => void refresh()} disabled={refreshing}><RefreshCw size={16} className={refreshing ? 'spin' : ''} /></button></div></header>

    <section className="op-hero"><div><div className="eyebrow">CROSS-STATION MEASUREMENT ANALYSIS</div><h1>Compare the station.<br /><em>Trust the agreement.</em></h1><p>Pair measurements from the same samples to assess station-to-station association, bias, and agreement.</p></div><div className="op-hero-tag"><ShieldCheck size={15} /> PAIRED SYNTHETIC STUDY</div></section>

    {error && <div className="op-error"><AlertTriangle size={17} /><div><strong>Station analysis unavailable</strong><span>{error}</span><small>Confirm the v0.6.0 backend patch is installed and the comparison study has been ingested.</small></div><button onClick={() => void refresh()}>Retry</button></div>}

    {!loading && studies.length === 0 && !error && <div className="op-empty panel"><ArrowLeftRight size={24} /><strong>No paired comparison studies found</strong><span>Run the station-comparison data generator and upload its CSV using POST /api/station-comparison/studies/ingest.</span></div>}

    <section className="panel op-filter-panel">
      <div className="op-filter-intro"><div className="op-filter-icon"><ArrowLeftRight size={18} /></div><div><strong>Comparison scope</strong><span>Choose a study and two stations with shared sample IDs.</span></div></div>
      <div className="op-filters">
        <label>STUDY<select value={studyId} onChange={(event) => {
          const next = studies.find((item) => item.study_id === event.target.value);
          setStudyId(event.target.value);
          if (next) { setReference(next.stations[0] ?? ''); setComparison(next.stations.find((station) => station !== (next.stations[0] ?? '')) ?? ''); setMetric(next.metrics[0] ?? 'optical_alignment'); }
        }}>{studies.map((item) => <option key={item.study_id} value={item.study_id}>{item.study_id}</option>)}</select></label>
        <label>REFERENCE STATION<select value={reference} onChange={(event) => setReference(event.target.value)}>{(selectedStudy?.stations ?? []).map((station) => <option key={station} value={station}>{station}</option>)}</select></label>
        <label>COMPARISON STATION<select value={comparison} onChange={(event) => setComparison(event.target.value)}>{(selectedStudy?.stations ?? []).filter((station) => station !== reference).map((station) => <option key={station} value={station}>{station}</option>)}</select></label>
        <label>METRIC<select value={metric} onChange={(event) => setMetric(event.target.value)}>{(selectedStudy?.metrics ?? []).map((name) => <option key={name} value={name}>{name.replace(/_/g, ' ')}</option>)}</select></label>
      </div>
    </section>

    {loading && <div className="op-empty panel">Loading paired station studies…</div>}
    {result && <>
      <section className="op-stat-grid">
        <Stat label="PEARSON CORRELATION" value={fmt(result.correlation, 4)} detail={`${result.pair_count} paired samples`} tone="blue" />
        <Stat label="MEAN STATION BIAS" value={`${signed(result.agreement.mean_bias)} ${result.unit}`} detail={`${comparison} minus ${reference}`} tone={Math.abs(result.agreement.mean_bias) > 0.1 ? 'amber' : 'green'} />
        <Stat label="MEAN ABSOLUTE ERROR" value={`${fmt(result.agreement.mae, 4)} ${result.unit}`} detail="Average absolute paired difference" tone="slate" />
        <Stat label="ROOT MEAN SQUARED ERROR" value={`${fmt(result.agreement.rmse, 4)} ${result.unit}`} detail="Penalizes larger disagreements" tone="slate" />
      </section>

      <section className="op-chart-grid">
        <article className="panel op-panel">
          <div className="op-panel-title"><div><span>ASSOCIATION</span><h2>Station measurement correlation</h2><p>{reference} on the x-axis; {comparison} on the y-axis. High correlation indicates association, not necessarily agreement.</p></div></div>
          <div className="op-chart"><ResponsiveContainer width="100%" height="100%"><ScatterChart margin={{ top: 12, right: 18, bottom: 18, left: 8 }}><CartesianGrid stroke="#e9edf3" strokeDasharray="3 5" /><XAxis type="number" domain={stationValueDomain} dataKey="reference_value" name={reference} tick={{ fill: '#8190a2', fontSize: 10 }} label={{ value: `${reference} (${result.unit})`, position: 'insideBottom', offset: -9, fontSize: 10, fill: '#778598' }} /><YAxis type="number" domain={stationValueDomain} dataKey="comparison_value" name={comparison} tick={{ fill: '#8190a2', fontSize: 10 }} label={{ value: `${comparison} (${result.unit})`, angle: -90, position: 'insideLeft', fontSize: 10, fill: '#778598' }} /><Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(value, name) => [`${Number(value).toFixed(4)} ${result.unit}`, String(name)]} labelFormatter={(label) => String(label ?? '')} /><Scatter data={scatterData} fill="#3478d4" fillOpacity={0.72} /></ScatterChart></ResponsiveContainer></div>
          <div className="op-regression">Regression: <strong>{comparison}</strong> = {fmt(result.regression.slope, 4)} × <strong>{reference}</strong> {result.regression.intercept >= 0 ? '+' : '−'} {fmt(Math.abs(result.regression.intercept), 4)} · R² {fmt(result.regression.r_squared, 4)}</div>
        </article>

        <article className="panel op-panel">
          <div className="op-panel-title"><div><span>AGREEMENT · BLAND–ALTMAN</span><h2>Difference versus pair mean</h2><p>Difference is {comparison} − {reference}. Dashed lines show mean bias and 95% limits of agreement.</p></div></div>
          <div className="op-chart"><ResponsiveContainer width="100%" height="100%"><ScatterChart margin={{ top: 12, right: 18, bottom: 18, left: 8 }}><CartesianGrid stroke="#e9edf3" strokeDasharray="3 5" /><XAxis type="number" domain={pairMeanDomain} dataKey="pair_mean" name="Pair mean" tick={{ fill: '#8190a2', fontSize: 10 }} label={{ value: `Pair mean (${result.unit})`, position: 'insideBottom', offset: -9, fontSize: 10, fill: '#778598' }} /><YAxis type="number" domain={differenceDomain} dataKey="difference" name="Difference" tick={{ fill: '#8190a2', fontSize: 10 }} label={{ value: `Difference (${result.unit})`, angle: -90, position: 'insideLeft', fontSize: 10, fill: '#778598' }} /><Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(value) => [`${Number(value).toFixed(4)} ${result.unit}`, 'Difference']} labelFormatter={(label) => String(label ?? '')} /><ReferenceLine y={result.agreement.mean_bias} stroke="#367fbd" strokeDasharray="4 4" label={{ value: 'Bias', fill: '#367fbd', fontSize: 9 }} /><ReferenceLine y={result.agreement.lower_95_percent_limits_of_agreement} stroke="#c38b42" strokeDasharray="5 4" /><ReferenceLine y={result.agreement.upper_95_percent_limits_of_agreement} stroke="#c38b42" strokeDasharray="5 4" /><Scatter data={scatterData} dataKey="difference" fill="#3c9a7a" fillOpacity={0.72} /></ScatterChart></ResponsiveContainer></div>
          <div className="op-loa"><span>Lower LoA <strong>{fmt(result.agreement.lower_95_percent_limits_of_agreement, 4)}</strong></span><span>Bias <strong>{fmt(result.agreement.mean_bias, 4)}</strong></span><span>Upper LoA <strong>{fmt(result.agreement.upper_95_percent_limits_of_agreement, 4)}</strong></span></div>
        </article>
      </section>

      <section className="panel op-table-panel"><div className="op-panel-title"><div><span>PAIRED SAMPLE DETAIL</span><h2>Station measurement pairs</h2><p>Each row is aligned by a shared sample ID.</p></div></div><div className="op-table-scroll"><table><thead><tr><th>SAMPLE</th><th>{reference}</th><th>{comparison}</th><th>PAIR MEAN</th><th>DIFFERENCE</th></tr></thead><tbody>{result.points.slice(0, 20).map((point) => <tr key={point.sample_id}><td><strong>{point.sample_id}</strong></td><td>{fmt(point.reference_value, 4)}</td><td>{fmt(point.comparison_value, 4)}</td><td>{fmt(point.pair_mean, 4)}</td><td className="op-number">{signed(point.difference, 4)}</td></tr>)}</tbody></table></div><div className="op-table-note">Showing {Math.min(20, result.points.length)} of {result.points.length} paired observations.</div></section>
      <div className="op-method-note"><Activity size={15} /><span>{result.method_note}</span></div>
      <footer className="page-footer"><span>OPTITRACK · STATION CORRELATION</span><span>{result.data_notice}</span></footer>
    </>}
  </>;
}
