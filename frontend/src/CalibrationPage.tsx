import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { AlertTriangle, CalendarClock, CheckCircle2, ClipboardList, Plus, RefreshCw, Wrench } from 'lucide-react';
import { operationsApi, type CalibrationSummary, type Instrument, type InstrumentHistory } from './api';

const dateTimeLocal = () => { const now = new Date(); return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16); };
const dateLabel = (value?: string | null) => value ? new Date(value).toLocaleDateString([], { year: 'numeric', month: 'short', day: 'numeric' }) : '—';
const toneFor = (status: Instrument['calibration_status']) => status === 'current' ? 'good' : status === 'due_soon' ? 'warn' : 'bad';
const labelFor = (status: Instrument['calibration_status']) => ({ current: 'Current', due_soon: 'Due soon', overdue: 'Overdue', uncalibrated: 'Uncalibrated', calibration_failed: 'Calibration failed' }[status]);

function Status({ instrument }: { instrument: Instrument }) {
  return <span className={`pill ${toneFor(instrument.calibration_status)}`}><span className="pill-dot" />{labelFor(instrument.calibration_status)}</span>;
}

export default function CalibrationPage() {
  const [summary, setSummary] = useState<CalibrationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [showRegister, setShowRegister] = useState(false);
  const [instrumentId, setInstrumentId] = useState('');
  const [stationId, setStationId] = useState('');
  const [manufacturer, setManufacturer] = useState('');
  const [model, setModel] = useState('');
  const [serialNumber, setSerialNumber] = useState('');
  const [intervalDays, setIntervalDays] = useState('180');
  const [activeAction, setActiveAction] = useState<{ type: 'calibration' | 'service'; instrumentId: string } | null>(null);
  const [calibratedAt, setCalibratedAt] = useState(dateTimeLocal());
  const [calibrationResult, setCalibrationResult] = useState<'passed' | 'failed'>('passed');
  const [performedBy, setPerformedBy] = useState('');
  const [certificateRef, setCertificateRef] = useState('');
  const [serviceDate, setServiceDate] = useState(dateTimeLocal());
  const [serviceType, setServiceType] = useState('preventive_maintenance');
  const [serviceStatus, setServiceStatus] = useState('completed');
  const [serviceDescription, setServiceDescription] = useState('');
  const [history, setHistory] = useState<InstrumentHistory | null>(null);
  const [busyAction, setBusyAction] = useState(false);

  const load = useCallback(async () => {
    setError('');
    try {
      const data = await operationsApi.calibrationSummary();
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load calibration records.');
    } finally { setLoading(false); setRefreshing(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const refresh = async () => { setRefreshing(true); await load(); };

  const submitInstrument = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusyAction(true); setError(''); setNotice('');
    try {
      await operationsApi.createInstrument({
        instrument_id: instrumentId.trim(), station_id: stationId.trim(),
        manufacturer: manufacturer.trim() || undefined, model: model.trim() || undefined,
        serial_number: serialNumber.trim() || undefined,
        calibration_interval_days: Number(intervalDays),
      });
      setNotice(`Instrument ${instrumentId.trim().toUpperCase()} registered.`);
      setInstrumentId(''); setStationId(''); setManufacturer(''); setModel(''); setSerialNumber('');
      setShowRegister(false); await load();
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to register instrument.'); }
    finally { setBusyAction(false); }
  };

  const submitCalibration = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeAction || activeAction.type !== 'calibration') return;
    setBusyAction(true); setError(''); setNotice('');
    try {
      await operationsApi.addCalibration(activeAction.instrumentId, {
        calibrated_at: new Date(calibratedAt).toISOString(), result: calibrationResult,
        performed_by: performedBy.trim(), certificate_ref: certificateRef.trim() || undefined,
      });
      setNotice(`Calibration record saved for ${activeAction.instrumentId}.`);
      setActiveAction(null); setPerformedBy(''); setCertificateRef(''); await load();
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to save calibration.'); }
    finally { setBusyAction(false); }
  };

  const submitService = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!activeAction || activeAction.type !== 'service') return;
    setBusyAction(true); setError(''); setNotice('');
    try {
      await operationsApi.addServiceRecord(activeAction.instrumentId, {
        event_date: new Date(serviceDate).toISOString(), event_type: serviceType,
        status: serviceStatus, description: serviceDescription.trim(), performed_by: performedBy.trim(),
      });
      setNotice(`Service event saved for ${activeAction.instrumentId}.`);
      setActiveAction(null); setServiceDescription(''); setPerformedBy(''); await load();
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to save service event.'); }
    finally { setBusyAction(false); }
  };

  const openHistory = async (instrument: Instrument) => {
    setError(''); setHistory(null);
    try { setHistory(await operationsApi.instrumentHistory(instrument.instrument_id)); }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to load instrument history.'); }
  };

  const instruments = summary?.instruments ?? [];

  return <>
    <header className="topbar op-topbar"><div><div className="breadcrumb">Workspace <span>/</span> Calibration management</div><div className="page-title">Instrument registry &amp; calibration</div></div><div className="topbar-actions"><span className="environment-tag"><span className="online-dot" />LOCAL ENVIRONMENT</span><button className="icon-button" aria-label="Refresh instrument registry" onClick={() => void refresh()} disabled={refreshing}><RefreshCw size={16} className={refreshing ? 'spin' : ''} /></button></div></header>

    <section className="op-hero"><div><div className="eyebrow">INSTRUMENT LIFECYCLE · CALIBRATION CONTROL</div><h1>Keep instruments ready.<br /><em>Make every calibration traceable.</em></h1><p>Track instrument ownership, calibration intervals, due dates, certificates, and maintenance history.</p></div><div className="op-hero-tag"><CalendarClock size={15} /> CALIBRATION SYSTEM OF RECORD</div></section>

    {error && <div className="op-error"><AlertTriangle size={17} /><div><strong>Instrument operation needs attention</strong><span>{error}</span><small>Review the API response and confirm the v0.6.0 backend is running.</small></div><button onClick={() => void refresh()}>Retry</button></div>}
    {notice && <div className="op-success"><CheckCircle2 size={16} /><span>{notice}</span><button onClick={() => setNotice('')} aria-label="Dismiss message">×</button></div>}

    <section className="op-stat-grid op-cal-stat-grid">
      <article className="op-stat-card blue"><span>REGISTERED INSTRUMENTS</span><strong>{summary?.total_instruments ?? '—'}</strong><small>Active instrument records</small></article>
      <article className="op-stat-card green"><span>CURRENT</span><strong>{summary?.current_count ?? '—'}</strong><small>Within calibration interval</small></article>
      <article className="op-stat-card amber"><span>DUE WITHIN 30 DAYS</span><strong>{summary?.due_soon_count ?? '—'}</strong><small>Upcoming calibration</small></article>
      <article className="op-stat-card slate"><span>UNCALIBRATED</span><strong>{summary?.uncalibrated_count ?? '—'}</strong><small>Registered without a calibration record</small></article>
      <article className="op-stat-card red"><span>OVERDUE / FAILED</span><strong>{(summary?.overdue_count ?? 0) + (summary?.calibration_failed_count ?? 0)}</strong><small>{summary?.overdue_count ?? 0} overdue · {summary?.calibration_failed_count ?? 0} failed</small></article>
    </section>

    <section className="panel op-table-panel op-instrument-panel">
      <div className="op-section-toolbar"><div className="op-panel-title"><div><span>INSTRUMENT REGISTRY</span><h2>Calibration status by instrument</h2><p>Statuses are calculated from the latest calibration record and configured interval.</p></div></div><button className="op-primary-button" onClick={() => { setShowRegister((value) => !value); setActiveAction(null); }}><Plus size={15} /> Register instrument</button></div>
      {showRegister && <form className="op-form-grid" onSubmit={submitInstrument}>
        <label>INSTRUMENT ID<input required value={instrumentId} onChange={(event) => setInstrumentId(event.target.value)} placeholder="INS-04" /></label>
        <label>STATION ID<input required value={stationId} onChange={(event) => setStationId(event.target.value)} placeholder="OPT-04" /></label>
        <label>MANUFACTURER<input value={manufacturer} onChange={(event) => setManufacturer(event.target.value)} placeholder="Manufacturer" /></label>
        <label>MODEL<input value={model} onChange={(event) => setModel(event.target.value)} placeholder="Model" /></label>
        <label>SERIAL NUMBER<input value={serialNumber} onChange={(event) => setSerialNumber(event.target.value)} placeholder="Serial number" /></label>
        <label>CALIBRATION INTERVAL (DAYS)<input required type="number" min="1" max="3650" value={intervalDays} onChange={(event) => setIntervalDays(event.target.value)} /></label>
        <div className="op-form-actions"><button className="op-primary-button" type="submit" disabled={busyAction}>{busyAction ? 'Saving…' : 'Save instrument'}</button><button className="op-secondary-button" type="button" onClick={() => setShowRegister(false)}>Cancel</button></div>
      </form>}

      {loading ? <div className="op-empty">Loading instrument registry…</div> : instruments.length ? <div className="op-table-scroll"><table><thead><tr><th>INSTRUMENT</th><th>STATION</th><th>MANUFACTURER / MODEL</th><th>LAST CALIBRATED</th><th>NEXT DUE</th><th>STATUS</th><th>ACTIONS</th></tr></thead><tbody>
        {instruments.map((instrument) => <tr key={instrument.instrument_id}><td><strong>{instrument.instrument_id}</strong><small className="op-cell-sub">{instrument.serial_number || 'Serial not recorded'}</small></td><td>{instrument.station_id}</td><td>{instrument.manufacturer || '—'}<small className="op-cell-sub">{instrument.model || '—'}</small></td><td>{dateLabel(instrument.last_calibrated_at)}</td><td>{dateLabel(instrument.next_calibration_due_at)}<small className="op-cell-sub">{instrument.days_until_due == null ? 'No due date' : instrument.days_until_due < 0 ? `${Math.abs(instrument.days_until_due)} days overdue` : `${instrument.days_until_due} days remaining`}</small></td><td><Status instrument={instrument} /></td><td><div className="op-row-actions"><button onClick={() => { setActiveAction({ type: 'calibration', instrumentId: instrument.instrument_id }); setPerformedBy(''); setCalibratedAt(dateTimeLocal()); setHistory(null); }}>Calibration</button><button onClick={() => { setActiveAction({ type: 'service', instrumentId: instrument.instrument_id }); setPerformedBy(''); setServiceDate(dateTimeLocal()); setHistory(null); }}>Service</button><button onClick={() => { setActiveAction(null); void openHistory(instrument); }}>History</button></div></td></tr>)}
      </tbody></table></div> : <div className="op-empty"><Wrench size={22} /><strong>No instruments registered</strong><span>Register an instrument or run the synthetic demo seed script in the backend directory.</span></div>}
    </section>

    {activeAction?.type === 'calibration' && <section className="panel op-action-panel"><div className="op-panel-title"><div><span>CALIBRATION RECORD</span><h2>Record calibration · {activeAction.instrumentId}</h2><p>A passing calibration advances the due date using the instrument's configured interval. A failed result remains prominently flagged.</p></div></div><form className="op-form-grid" onSubmit={submitCalibration}><label>CALIBRATED AT<input required type="datetime-local" value={calibratedAt} onChange={(event) => setCalibratedAt(event.target.value)} /></label><label>RESULT<select value={calibrationResult} onChange={(event) => setCalibrationResult(event.target.value as 'passed' | 'failed')}><option value="passed">Passed</option><option value="failed">Failed</option></select></label><label>PERFORMED BY<input required value={performedBy} onChange={(event) => setPerformedBy(event.target.value)} placeholder="Technician name / ID" /></label><label>CERTIFICATE REFERENCE<input value={certificateRef} onChange={(event) => setCertificateRef(event.target.value)} placeholder="Certificate ID or URL reference" /></label><div className="op-form-actions"><button className="op-primary-button" type="submit" disabled={busyAction}>{busyAction ? 'Saving…' : 'Save calibration'}</button><button className="op-secondary-button" type="button" onClick={() => setActiveAction(null)}>Cancel</button></div></form></section>}

    {activeAction?.type === 'service' && <section className="panel op-action-panel"><div className="op-panel-title"><div><span>SERVICE HISTORY</span><h2>Record service event · {activeAction.instrumentId}</h2><p>Record maintenance, repair, inspection, or other lifecycle activity.</p></div></div><form className="op-form-grid" onSubmit={submitService}><label>EVENT DATE<input required type="datetime-local" value={serviceDate} onChange={(event) => setServiceDate(event.target.value)} /></label><label>EVENT TYPE<select value={serviceType} onChange={(event) => setServiceType(event.target.value)}><option value="preventive_maintenance">Preventive maintenance</option><option value="repair">Repair</option><option value="inspection">Inspection</option><option value="cleaning">Cleaning</option><option value="firmware_update">Firmware update</option></select></label><label>STATUS<select value={serviceStatus} onChange={(event) => setServiceStatus(event.target.value)}><option value="completed">Completed</option><option value="in_progress">In progress</option><option value="pending">Pending</option></select></label><label>PERFORMED BY<input required value={performedBy} onChange={(event) => setPerformedBy(event.target.value)} placeholder="Technician name / ID" /></label><label className="op-form-wide">DESCRIPTION<textarea required minLength={3} value={serviceDescription} onChange={(event) => setServiceDescription(event.target.value)} placeholder="Describe the service activity…" /></label><div className="op-form-actions"><button className="op-primary-button" type="submit" disabled={busyAction}>{busyAction ? 'Saving…' : 'Save service event'}</button><button className="op-secondary-button" type="button" onClick={() => setActiveAction(null)}>Cancel</button></div></form></section>}

    {history && <section className="panel op-table-panel"><div className="op-section-toolbar"><div className="op-panel-title"><div><span>INSTRUMENT AUDIT TRAIL</span><h2>{history.instrument.instrument_id} · {history.instrument.station_id}</h2><p>Calibration certificates and maintenance/service events.</p></div></div><button className="op-secondary-button" onClick={() => setHistory(null)}>Close history</button></div><h3 className="op-subheading">Calibration records</h3><div className="op-table-scroll"><table><thead><tr><th>CALIBRATED</th><th>NEXT DUE</th><th>RESULT</th><th>PERFORMED BY</th><th>CERTIFICATE</th></tr></thead><tbody>{history.calibration_records.map((record) => <tr key={record.id}><td>{dateLabel(record.calibrated_at)}</td><td>{dateLabel(record.due_at)}</td><td><span className={`pill ${record.result === 'passed' ? 'good' : 'bad'}`}>{record.result}</span></td><td>{record.performed_by}</td><td>{record.certificate_ref || '—'}</td></tr>)}{!history.calibration_records.length && <tr><td colSpan={5} className="empty-table">No calibration records.</td></tr>}</tbody></table></div><h3 className="op-subheading">Service records</h3><div className="op-table-scroll"><table><thead><tr><th>DATE</th><th>EVENT</th><th>STATUS</th><th>DESCRIPTION</th><th>PERFORMED BY</th></tr></thead><tbody>{history.service_records.map((record) => <tr key={record.id}><td>{dateLabel(record.event_date)}</td><td>{record.event_type.replace(/_/g, ' ')}</td><td>{record.status}</td><td>{record.description}</td><td>{record.performed_by}</td></tr>)}{!history.service_records.length && <tr><td colSpan={5} className="empty-table">No service records.</td></tr>}</tbody></table></div></section>}

    <div className="op-method-note"><ClipboardList size={15} /><span>{summary?.data_notice ?? 'Calibration and service records are maintained as a local instrument lifecycle register.'} Calibration status is derived from due dates and the latest recorded result.</span></div>
    <footer className="page-footer"><span>OPTITRACK · INSTRUMENT CALIBRATION</span><span>Demo registry records are synthetic; replace with verified instrument records before operational use.</span></footer>
  </>;
}
