const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

export interface Summary {
  total_measurements?: number;
  station_count?: number;
  metric_count?: number;
  average_measured_value?: number;
  out_of_spec_count?: number;
  out_of_spec_rate?: number;
  latest_measurement_at?: string;
  data_notice?: string;
}

export interface DataQualityCheck {
  check_id: string;
  label: string;
  status: 'healthy' | 'warning' | 'critical';
  issue_count: number;
  message: string;
}

export interface DataQualitySummary {
  overall_status: 'healthy' | 'warning' | 'critical';
  measurement_count: number;
  ingestion_batch_count: number;
  rows_received_total: number;
  rows_inserted_total: number;
  rows_skipped_total: number;
  completeness_rate: number;
  missing_metadata_count: number;
  invalid_spec_count: number;
  non_finite_measurement_count: number;
  duplicate_group_count: number;
  duplicate_excess_count: number;
  schema_drift_batch_count: number;
  missing_column_batch_count: number;
  warning_batch_count: number;
  out_of_spec_count: number;
  checks: DataQualityCheck[];
  data_notice: string;
}

export interface OpsAlert {
  alert_key: string;
  category: string;
  severity: 'critical' | 'warning' | 'info';
  title: string;
  message: string;
  source: string;
  created_at?: string | null;
  details?: Record<string, unknown>;
  acknowledged: boolean;
  acknowledged_by?: string | null;
  acknowledged_at?: string | null;
  acknowledgement_note?: string | null;
}

export interface AlertSummary {
  total_count: number;
  open_count: number;
  acknowledged_count: number;
  critical_count: number;
  warning_count: number;
  alerts: OpsAlert[];
  data_notice: string;
}

export interface IngestionBatchSummary {
  id: number;
  filename: string;
  rows_received: number;
  rows_inserted: number;
  rows_skipped: number;
  warnings: string[];
  errors: Array<{ row?: number; error?: string }>;
  created_at?: string | null;
}

export interface Station {
  station_id: string;
  measurement_count?: number;
  metric_count?: number;
}

export interface Measurement {
  id?: number;
  measurement_id?: number;
  timestamp?: string;
  station_id?: string;
  instrument_id?: string;
  operator_id?: string;
  sample_id?: string;
  metric_name?: string;
  measured_value?: number;
  value?: number;
  unit?: string;
  spec_lower?: number;
  spec_upper?: number;
  batch_id?: string | number;
  source_file?: string;
}

export interface ChartPoint {
  measurement_id?: number;
  timestamp?: string;
  measured_value?: number;
  value?: number;
  out_of_control?: boolean;
  [key: string]: unknown;
}

export interface ControlChart {
  station_id: string;
  metric_name: string;
  chart_type?: string;
  measurement_count?: number;
  individuals?: { center_line?: number; ucl?: number; lcl?: number; out_of_control_count?: number };
  moving_range?: { center_line?: number; ucl?: number; lcl?: number; out_of_control_count?: number };
  points?: ChartPoint[];
}

export interface Capability {
  station_id: string;
  metric_name: string;
  measurement_count?: number;
  specification?: { lower?: number; upper?: number };
  mean?: number;
  sample_standard_deviation?: number;
  within_process_sigma_estimate?: number;
  cp?: number;
  cpk?: number;
  pp?: number;
  ppk?: number;
  out_of_spec_count?: number;
  out_of_spec_rate?: number;
  basic_i_mr_stability_check?: string;
  interpretation_note?: string;
}

export interface Drift {
  station_id: string;
  metric_name: string;
  measurement_count?: number;
  slope_per_hour?: number;
  r_squared?: number;
  early_window_mean?: number;
  late_window_mean?: number;
  late_minus_early_mean?: number;
  slope_alert_threshold?: number;
  window_shift_alert_threshold?: number;
  direction?: string;
  drift_detected?: boolean;
  method_note?: string;
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`${response.status} ${response.statusText}: ${body.slice(0, 240)}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => get<unknown>('/api/health'),
  summary: () => get<Summary>('/api/summary'),
  stations: () => get<Station[]>('/api/stations'),
  measurements: (limit = 12) => get<Measurement[]>(`/api/measurements?limit=${limit}`),
  controlChart: (station: string, metric: string) => get<ControlChart>(`/api/analytics/control-chart?station_id=${encodeURIComponent(station)}&metric_name=${encodeURIComponent(metric)}`),
  capability: (station: string, metric: string) => get<Capability>(`/api/analytics/process-capability?station_id=${encodeURIComponent(station)}&metric_name=${encodeURIComponent(metric)}`),
  drift: (station: string, metric: string) => get<Drift>(`/api/analytics/drift?station_id=${encodeURIComponent(station)}&metric_name=${encodeURIComponent(metric)}&slope_threshold_per_hour=0.25`),
  gaugeRRStudies: () => get<GaugeRRStudySummary[]>('/api/gauge-rr/studies'),
  gaugeRRAnalysis: (studyId: string) => get<GaugeRRAnalysis>(`/api/analytics/gauge-rr?study_id=${encodeURIComponent(studyId)}`),
  dataQualitySummary: () => get<DataQualitySummary>('/api/data-quality/summary'),
  alerts: () => get<AlertSummary>('/api/alerts'),
  ingestionBatches: (limit = 20) => get<IngestionBatchSummary[]>(`/api/ingestion-batches?limit=${limit}`),
  acknowledgeAlert: (alertKey: string, acknowledgedBy: string, note?: string) =>
    postJson<{ alert_key: string; acknowledged: boolean; acknowledged_by: string; acknowledged_at: string; note?: string | null }>(
      `/api/alerts/${encodeURIComponent(alertKey)}/acknowledge`, { acknowledged_by: acknowledgedBy, note },
    ),
};

export interface GaugeRRStudySummary {
  study_id: string;
  station_id: string;
  instrument_id: string;
  metric_name: string;
  measurement_count: number;
  part_count: number;
  operator_count: number;
  trial_count: number;
}

export interface GaugeRRComponent {
  variance: number;
  standard_deviation: number;
  study_variation_6_sigma: number;
  percent_contribution: number;
  percent_study_variation: number;
  percent_tolerance: number | null;
}

export interface GaugeRRMean {
  operator_id?: string;
  part_id?: string;
  mean: number;
}

export interface GaugeRRAnovaRow {
  df: number;
  sum_squares: number;
  mean_square: number;
}

export interface GaugeRRAnalysis {
  study_id: string;
  study_design: string;
  station_id: string;
  instrument_id: string;
  metric_name: string;
  unit: string;
  measurement_count: number;
  part_count: number;
  operator_count: number;
  trials_per_part_operator: number;
  specification: { lower: number; upper: number; tolerance: number };
  grand_mean: number;
  variance_components: {
    repeatability: GaugeRRComponent;
    operator: GaugeRRComponent;
    part_operator_interaction: GaugeRRComponent;
    reproducibility: GaugeRRComponent;
    total_gauge_rr: GaugeRRComponent;
    part_to_part: GaugeRRComponent;
    total_variation: GaugeRRComponent;
  };
  key_results: {
    total_gauge_rr_percent_contribution: number;
    total_gauge_rr_percent_study_variation: number;
    total_gauge_rr_percent_tolerance: number | null;
    repeatability_percent_contribution: number;
    reproducibility_percent_contribution: number;
    part_to_part_percent_contribution: number;
    number_of_distinct_categories: number | null;
  };
  operator_means: GaugeRRMean[];
  part_means: GaugeRRMean[];
  anova: {
    part: GaugeRRAnovaRow;
    operator: GaugeRRAnovaRow;
    part_operator_interaction: GaugeRRAnovaRow;
    repeatability: GaugeRRAnovaRow;
  };
  method_note: string;
  data_notice: string;
}

export interface StationComparisonStudy {
  study_id: string;
  measurement_count: number;
  station_count: number;
  sample_count: number;
  metric_count: number;
  stations: string[];
  metrics: string[];
}

export interface StationCorrelationPoint {
  sample_id: string;
  reference_value: number;
  comparison_value: number;
  pair_mean: number;
  difference: number;
}

export interface StationCorrelation {
  study_id: string;
  metric_name: string;
  unit: string;
  reference_station_id: string;
  comparison_station_id: string;
  pair_count: number;
  correlation: number;
  regression: { slope: number; intercept: number; r_squared: number | null };
  agreement: {
    mean_bias: number;
    standard_deviation_of_difference: number;
    mae: number;
    rmse: number;
    lower_95_percent_limits_of_agreement: number;
    upper_95_percent_limits_of_agreement: number;
  };
  points: StationCorrelationPoint[];
  method_note: string;
  data_notice: string;
}

export interface Instrument {
  instrument_id: string;
  station_id: string;
  manufacturer?: string | null;
  model?: string | null;
  serial_number?: string | null;
  calibration_interval_days: number;
  last_calibrated_at?: string | null;
  next_calibration_due_at?: string | null;
  days_until_due?: number | null;
  calibration_status: 'current' | 'due_soon' | 'overdue' | 'uncalibrated' | 'calibration_failed';
  latest_calibration_result?: string | null;
  active: boolean;
  notes?: string | null;
}

export interface CalibrationSummary {
  total_instruments: number;
  current_count: number;
  due_soon_count: number;
  overdue_count: number;
  uncalibrated_count: number;
  calibration_failed_count: number;
  instruments: Instrument[];
  data_notice: string;
}

export interface InstrumentHistory {
  instrument: Instrument;
  calibration_records: Array<{
    id: number; calibrated_at: string; due_at: string; result: string;
    performed_by: string; certificate_ref?: string | null; notes?: string | null;
  }>;
  service_records: Array<{
    id: number; event_date: string; event_type: string; status: string;
    description: string; performed_by: string;
  }>;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`${response.status} ${response.statusText}: ${text.slice(0, 300)}`);
  }
  return response.json() as Promise<T>;
}

export const operationsApi = {
  comparisonStudies: () => get<StationComparisonStudy[]>('/api/station-comparison/studies'),
  stationCorrelation: (studyId: string, reference: string, comparison: string, metric: string) =>
    get<StationCorrelation>(`/api/analytics/station-correlation?study_id=${encodeURIComponent(studyId)}&reference_station_id=${encodeURIComponent(reference)}&comparison_station_id=${encodeURIComponent(comparison)}&metric_name=${encodeURIComponent(metric)}`),
  calibrationSummary: () => get<CalibrationSummary>('/api/calibration/summary'),
  instruments: () => get<Instrument[]>('/api/instruments'),
  createInstrument: (payload: {
    instrument_id: string; station_id: string; manufacturer?: string; model?: string;
    serial_number?: string; calibration_interval_days: number; notes?: string;
  }) => postJson<Instrument>('/api/instruments', payload),
  addCalibration: (instrumentId: string, payload: {
    calibrated_at: string; result: 'passed' | 'failed'; performed_by: string;
    certificate_ref?: string; notes?: string;
  }) => postJson<{ record_id: number; instrument: Instrument; result: string }>(`/api/instruments/${encodeURIComponent(instrumentId)}/calibrations`, payload),
  addServiceRecord: (instrumentId: string, payload: {
    event_date: string; event_type: string; status: string;
    description: string; performed_by: string;
  }) => postJson<{ record_id: number; instrument_id: string }>(`/api/instruments/${encodeURIComponent(instrumentId)}/service-records`, payload),
  instrumentHistory: (instrumentId: string) => get<InstrumentHistory>(`/api/instruments/${encodeURIComponent(instrumentId)}/history`),
};
