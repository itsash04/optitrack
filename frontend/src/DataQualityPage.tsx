import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle, Bell, CheckCircle2, CircleAlert, ClipboardCheck,
  Database, FileWarning, RefreshCw, ShieldCheck, ShieldX,
} from 'lucide-react';
import { api, type AlertSummary, type DataQualitySummary, type IngestionBatchSummary, type OpsAlert } from './api';

const dateTime = (value?: string | null) => value
  ? new Date(value).toLocaleString([], { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' })
  : '—';
const fmt = (value: number | undefined) => value == null ? '—' : value.toLocaleString();

function StatusPill({ status }: { status: 'healthy' | 'warning' | 'critical' }) {
  const label = status === 'healthy' ? 'Healthy' : status === 'warning' ? 'Review' : 'Critical';
  const tone = status === 'healthy' ? 'good' : status === 'warning' ? 'warn' : 'bad';
  return <span className={`pill ${tone}`}><span className="pill-dot" />{label}</span>;
}

function SeverityPill({ severity }: { severity: OpsAlert['severity'] }) {
  const tone = severity === 'critical' ? 'bad' : severity === 'warning' ? 'warn' : 'neutral';
  return <span className={`pill ${tone}`}><span className="pill-dot" />{severity}</span>;
}

export default function DataQualityPage() {
  const [quality, setQuality] = useState<DataQualitySummary | null>(null);
  const [alertSummary, setAlertSummary] = useState<AlertSummary | null>(null);
  const [batches, setBatches] = useState<IngestionBatchSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [acknowledgedBy, setAcknowledgedBy] = useState('DEMO-OPERATOR');
  const [filter, setFilter] = useState<'open' | 'all' | 'acknowledged'>('open');
  const [busyKey, setBusyKey] = useState('');

  const load = useCallback(async (showSpinner = false) => {
    if (showSpinner) setRefreshing(true);
    setError('');
    try {
      const [qualityData, alertData, batchData] = await Promise.all([
        api.dataQualitySummary(), api.alerts(), api.ingestionBatches(20),
      ]);
      setQuality(qualityData);
      setAlertSummary(alertData);
      setBatches(batchData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load data-quality information.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const filteredAlerts = useMemo(() => {
    const items = alertSummary?.alerts ?? [];
    if (filter === 'open') return items.filter((item) => !item.acknowledged);
    if (filter === 'acknowledged') return items.filter((item) => item.acknowledged);
    return items;
  }, [alertSummary, filter]);

  const acknowledge = async (alert: OpsAlert) => {
    const actor = acknowledgedBy.trim();
    if (!actor) {
      setError('Enter an operator ID before acknowledging an alert.');
      return;
    }
    setBusyKey(alert.alert_key);
    setError('');
    setNotice('');
    try {
      await api.acknowledgeAlert(alert.alert_key, actor);
      setNotice(`Acknowledged: ${alert.title}`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to acknowledge alert.');
    } finally {
      setBusyKey('');
    }
  };

  const checks = quality?.checks ?? [];
  const openAlerts = alertSummary?.open_count ?? 0;
  const criticalAlerts = alertSummary?.critical_count ?? 0;

  return <>
    <header className="topbar op-topbar">
      <div><div className="breadcrumb">Workspace <span>/</span> Data quality</div><div className="page-title">Data quality &amp; alert center</div></div>
      <div className="topbar-actions"><span className="environment-tag"><span className="online-dot" />LOCAL ENVIRONMENT</span><button className="icon-button" aria-label="Refresh data quality" onClick={() => void load(true)} disabled={refreshing}><RefreshCw size={16} className={refreshing ? 'spin' : ''} /></button></div>
    </header>

    <section className="dq-hero">
      <div><div className="eyebrow">DATA TRUST · OPERATIONAL MONITORING</div><h1>Know what entered.<br /><em>Know what needs attention.</em></h1><p>Review ingestion quality, measurement integrity, process signals, and instrument alerts in one place.</p></div>
      <div className="op-hero-tag"><ShieldCheck size={15} /> RULE-BASED MONITORING</div>
    </section>

    {error && <div className="op-error"><AlertTriangle size={17} /><div><strong>Data quality workspace needs attention</strong><span>{error}</span><small>Confirm the OptiTrack v0.7.0 backend is running and its new routes are available.</small></div><button onClick={() => void load(true)}>Retry</button></div>}
    {notice && <div className="op-success"><CheckCircle2 size={16} /><span>{notice}</span><button onClick={() => setNotice('')} aria-label="Dismiss message">×</button></div>}

    <section className="dq-status-strip panel">
      <div className={`dq-status-icon ${quality?.overall_status ?? 'healthy'}`}>{quality?.overall_status === 'critical' ? <ShieldX size={20} /> : quality?.overall_status === 'warning' ? <CircleAlert size={20} /> : <ShieldCheck size={20} />}</div>
      <div className="dq-status-copy"><strong>Overall data quality</strong><span>{quality?.overall_status === 'critical' ? 'Critical validation issues were found.' : quality?.overall_status === 'warning' ? 'Some checks require review; stored records remain available.' : 'The current quality checks did not find ingestion-integrity issues.'}</span></div>
      <StatusPill status={quality?.overall_status ?? 'healthy'} />
    </section>

    <section className="op-stat-grid dq-stat-grid">
      <article className="op-stat-card blue"><span>MEASUREMENTS STORED</span><strong>{fmt(quality?.measurement_count)}</strong><small>Records in PostgreSQL</small></article>
      <article className="op-stat-card amber"><span>ROWS SKIPPED</span><strong>{fmt(quality?.rows_skipped_total)}</strong><small>Rejected during ingestion validation</small></article>
      <article className="op-stat-card red"><span>DUPLICATE EXCESS ROWS</span><strong>{fmt(quality?.duplicate_excess_count)}</strong><small>{fmt(quality?.duplicate_group_count)} duplicate identity group(s)</small></article>
      <article className="op-stat-card slate"><span>SCHEMA DRIFT BATCHES</span><strong>{fmt(quality?.schema_drift_batch_count)}</strong><small>{fmt(quality?.missing_column_batch_count)} batch(es) missing required columns</small></article>
      <article className="op-stat-card green"><span>METADATA COMPLETENESS</span><strong>{quality ? `${quality.completeness_rate.toFixed(2)}%` : '—'}</strong><small>{fmt(quality?.missing_metadata_count)} incomplete row(s)</small></article>
    </section>

    <section className="dq-layout-grid">
      <article className="panel dq-check-panel">
        <div className="op-panel-title"><div><span>VALIDATION COVERAGE</span><h2>Data quality checks</h2><p>Checks are computed from stored measurements and ingestion-batch reports.</p></div></div>
        <div className="dq-check-list">
          {checks.map((check) => <div className="dq-check-row" key={check.check_id}>
            <div className={`dq-check-icon ${check.status}`}>{check.status === 'healthy' ? <CheckCircle2 size={16} /> : check.status === 'warning' ? <CircleAlert size={16} /> : <ShieldX size={16} />}</div>
            <div className="dq-check-copy"><strong>{check.label}</strong><span>{check.message}</span></div>
            <div className="dq-check-count"><strong>{fmt(check.issue_count)}</strong><StatusPill status={check.status} /></div>
          </div>)}
          {!checks.length && <div className="op-empty">{loading ? 'Loading quality checks…' : 'No quality-check results returned.'}</div>}
        </div>
      </article>

      <article className="panel dq-alert-panel">
        <div className="op-section-toolbar"><div className="op-panel-title"><div><span>LIVE RULE ENGINE</span><h2>Alert center</h2><p>Control-chart, drift, calibration, specification, and ingestion alerts.</p></div></div><span className="dq-open-count"><Bell size={14} /> {openAlerts} open</span></div>
        <div className="dq-alert-toolbar">
          <label>ACKNOWLEDGED BY<input value={acknowledgedBy} onChange={(event) => setAcknowledgedBy(event.target.value)} maxLength={120} /></label>
          <div className="dq-filter-tabs">
            <button className={filter === 'open' ? 'active' : ''} onClick={() => setFilter('open')}>Open</button>
            <button className={filter === 'all' ? 'active' : ''} onClick={() => setFilter('all')}>All</button>
            <button className={filter === 'acknowledged' ? 'active' : ''} onClick={() => setFilter('acknowledged')}>Acknowledged</button>
          </div>
        </div>
        <div className="dq-alert-list">
          {filteredAlerts.map((alert) => <div className={`dq-alert-card ${alert.acknowledged ? 'acknowledged' : ''}`} key={alert.alert_key}>
            <div className={`dq-alert-icon ${alert.severity}`}>{alert.severity === 'critical' ? <AlertTriangle size={16} /> : alert.category === 'calibration' ? <ClipboardCheck size={16} /> : <FileWarning size={16} />}</div>
            <div className="dq-alert-copy"><div className="dq-alert-heading"><strong>{alert.title}</strong><SeverityPill severity={alert.severity} />{alert.acknowledged && <span className="dq-ack-state">Acknowledged</span>}</div><p>{alert.message}</p><small>{alert.category.replace(/_/g, ' ')} · {alert.source}{alert.created_at ? ` · ${dateTime(alert.created_at)}` : ''}</small>{alert.acknowledged && alert.acknowledged_by && <small>Acknowledged by {alert.acknowledged_by} · {dateTime(alert.acknowledged_at)}</small>}</div>
            {!alert.acknowledged && <button className="op-secondary-button dq-ack-button" onClick={() => void acknowledge(alert)} disabled={busyKey === alert.alert_key}>{busyKey === alert.alert_key ? 'Saving…' : 'Acknowledge'}</button>}
          </div>)}
          {!filteredAlerts.length && <div className="dq-no-alerts"><CheckCircle2 size={22} /><strong>{filter === 'acknowledged' ? 'No acknowledged alerts yet' : 'No open alerts'}</strong><span>{filter === 'open' ? 'The current rule checks have no active alerts.' : 'Alerts will appear here when a rule is triggered.'}</span></div>}
        </div>
        <div className="dq-alert-footer"><span>{criticalAlerts} critical · {alertSummary?.warning_count ?? 0} warning open</span><span>{alertSummary?.acknowledged_count ?? 0} acknowledged</span></div>
      </article>
    </section>

    <section className="panel op-table-panel dq-batch-panel">
      <div className="op-panel-title"><div><span>INGESTION AUDIT TRAIL</span><h2>Recent ingestion batches</h2><p>Each batch retains its row counts, warnings, and a sample of validation errors.</p></div></div>
      <div className="op-table-scroll"><table><thead><tr><th>BATCH</th><th>FILE</th><th>RECEIVED</th><th>INSERTED</th><th>SKIPPED</th><th>WARNINGS</th><th>CREATED</th></tr></thead><tbody>
        {batches.map((batch) => <tr key={batch.id}><td><strong>#{batch.id}</strong></td><td>{batch.filename}</td><td>{fmt(batch.rows_received)}</td><td>{fmt(batch.rows_inserted)}</td><td><span className={batch.rows_skipped ? 'dq-bad-number' : ''}>{fmt(batch.rows_skipped)}</span></td><td>{batch.warnings?.length ? <span className="pill warn">{batch.warnings.length} warning(s)</span> : <span className="pill good">None</span>}</td><td>{dateTime(batch.created_at)}</td></tr>)}
        {!batches.length && <tr><td colSpan={7} className="empty-table">{loading ? 'Loading ingestion batches…' : 'No ingestion batches found.'}</td></tr>}
      </tbody></table></div>
    </section>

    <div className="dq-method-note"><Database size={14} /><span>Alerts are generated dynamically from the current synthetic measurement, ingestion, process-monitoring, and calibration records. Acknowledgements are stored in the local database; they do not delete or suppress the underlying issue.</span></div>
    <footer className="page-footer"><span>OPTITRACK · DATA QUALITY &amp; ALERTS · 0.7.0</span><span>{quality?.data_notice ?? 'Synthetic demonstration data only.'}</span></footer>
  </>;
}
