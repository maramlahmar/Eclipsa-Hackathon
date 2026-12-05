import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, BellRing, RefreshCw, Send, ShieldCheck } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { toIncidentZone } from "../../components/map/incidentZones";
import { useI18n } from "../../i18n/I18nContext";
import { api } from "../../services/api";
import type { P1IncidentObservation, Priority } from "../../types";
import {
  buildGeographicContext,
  buildReport,
  enrichIncidentFromObservations,
  filterIncidents,
  getWilayaOptions,
  normalizeIncident,
  reportIdFor,
} from "./authorityEngine";
import type { AuthorityIncident, IncidentFilters, IncidentStatus } from "./authorityTypes";
import { assignAuthorities, loadWilayaBoundaries, resolveJurisdiction } from "./jurisdiction";
import { IncidentMap } from "./IncidentMap";
import { IncidentReportPreview } from "./IncidentReportPreview";
import { IncidentSelector } from "./IncidentSelector";
import { IncidentSummary } from "./IncidentSummary";
import "./authority.css";

const STATUS_OPTIONS: IncidentStatus[] = ["Detected", "Under Verification", "Confirmed", "False Positive", "Resolved"];
const SEVERITY_OPTIONS: Priority[] = ["Critical", "High", "Medium", "Low"];
const DEFAULT_FILTERS: IncidentFilters = { status: "all", wilaya: "all", severity: "all", date: "" };

type WarningItem = any;

export function AuthorityPage({ onOpenAlerts, initialIncidentId }: { onOpenAlerts?: () => void; initialIncidentId?: string | null }) {
  const { t } = useI18n();
  const [rawIncidents, setRawIncidents] = useState<any[]>([]);
  const [incidentsLoading, setIncidentsLoading] = useState(true);
  const [incidentsError, setIncidentsError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<IncidentFilters>(DEFAULT_FILTERS);
  const [observations, setObservations] = useState<P1IncidentObservation[]>([]);
  const [geofences, setGeofences] = useState<any>(null);
  const [boundaries, setBoundaries] = useState<any[]>([]);
  const [reportGeneratedAt] = useState(new Date().toISOString());
  const [alerts, setAlerts] = useState<any[]>([]);
  const [warnings, setWarnings] = useState<WarningItem[]>([]);
  const [provider, setProvider] = useState<any>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadIncidents = useCallback(async () => {
    setIncidentsLoading(true);
    setIncidentsError(null);
    try {
      let response = await api.p1Incidents(200);
      let items = Array.isArray(response?.items) ? response.items : [];
      if (!items.length) {
        await api.p1Run(1500);
        response = await api.p1Incidents(200);
        items = Array.isArray(response?.items) ? response.items : [];
      }
      setRawIncidents(items);
      setSelectedId((current) => {
        const ids = items.map((item: any) => String(item?.incident_id || item?.id || ""));
        if (initialIncidentId && ids.includes(initialIncidentId)) return initialIncidentId;
        if (current && ids.includes(current)) return current;
        return ids[0] || null;
      });
    } catch (error) {
      setIncidentsError(error instanceof Error ? error.message : String(error));
    } finally {
      setIncidentsLoading(false);
    }
  }, []);

  const loadWarnings = useCallback(async (incidentId?: string | null) => {
    try {
      const res = await api.p3PublicWarnings(incidentId ? { incidentId, limit: 50 } : { limit: 50 });
      setWarnings(Array.isArray(res?.items) ? res.items : []);
      setProvider(res?.provider || null);
    } catch {
      // keep existing
    }
  }, []);

  useEffect(() => { void loadIncidents(); }, [loadIncidents]);
  useEffect(() => {
    if (!initialIncidentId) return;
    // When coming from AlertBrain, select the same canonical incident.
    setSelectedId((current) => (current === initialIncidentId ? current : initialIncidentId));
  }, [initialIncidentId]);
  useEffect(() => { api.p3Alerts().then((r: any) => setAlerts(Array.isArray(r?.items) ? r.items : [])).catch(() => {}); }, []);
  useEffect(() => { void loadWarnings(selectedId); }, [selectedId, loadWarnings]);
  useEffect(() => {
    let active = true;
    api.geofences().then((p) => { if (active) setGeofences(p); }).catch(() => {});
    loadWilayaBoundaries().then((items) => { if (active) setBoundaries(items); }).catch(() => {});
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (!selectedId) { setObservations([]); return; }
    let active = true;
    api.p1IncidentObservations(selectedId).then((payload) => {
      if (!active) return;
      setObservations(Array.isArray(payload?.items) ? payload.items : []);
    }).catch(() => { if (active) setObservations([]); });
    return () => { active = false; };
  }, [selectedId]);

  const incidents = useMemo<AuthorityIncident[]>(() => {
    return rawIncidents.map((raw): AuthorityIncident | null => {
      const id = String(raw?.incident_id || raw?.id || "");
      if (!id) return null;
      const base = normalizeIncident(raw, undefined);
      const jurisdiction = resolveJurisdiction(base, boundaries, geofences);
      return { ...base, wilaya: jurisdiction.wilaya, commune: jurisdiction.commune, jurisdiction };
    }).filter((x): x is AuthorityIncident => x !== null);
  }, [rawIncidents, boundaries, geofences]);

  const selectedBase = useMemo(() => incidents.find((i) => i.id === selectedId) || null, [incidents, selectedId]);
  const selectedIncident = useMemo(() => selectedBase ? enrichIncidentFromObservations(selectedBase, observations) : null, [selectedBase, observations]);
  const selectedJurisdiction = selectedIncident?.jurisdiction || null;
  const zone = selectedIncident ? toIncidentZone(selectedIncident.raw) : null;
  const geographicContext = useMemo(() => selectedIncident ? buildGeographicContext(selectedIncident, geofences) : null, [selectedIncident, geofences]);
  const report = useMemo(() => (selectedIncident && geographicContext) ? buildReport(selectedIncident, observations, reportIdFor(selectedIncident.id, reportGeneratedAt), reportGeneratedAt, geographicContext) : null, [selectedIncident, observations, reportGeneratedAt, geographicContext]);
  const filteredIncidents = useMemo(() => filterIncidents(incidents, query, filters), [incidents, query, filters]);
  const wilayaOptions = useMemo(() => getWilayaOptions(incidents), [incidents]);
  const relatedAlert = useMemo(() => alerts.find((a) => String(a?.incident_id || "") === String(selectedId)) || null, [alerts, selectedId]);

  const draftMessage = () => {
    if (!selectedIncident) return "";
    const lat = Number(selectedIncident.latitude ?? 0).toFixed(5);
    const lon = Number(selectedIncident.longitude ?? 0).toFixed(5);
    return `VIGIFEU DZ - Alerte institutionnelle (brouillon)\nIncident: ${selectedIncident.id}\nAlerte: ${relatedAlert?.alert_id || "N/A"}\nLocalisation: ${lat}, ${lon}\nStatut: ${selectedIncident.status}\nPrioritÃ©: ${selectedIncident.priority}\nMessage: vÃ©rification humaine requise avant toute diffusion.`;
  };

  const doCreate = async () => {
    if (!selectedIncident) return;
    setBusy("create"); setFeedback(null);
    try {
      const msg = (message || draftMessage()).trim();
      const res = await api.p3CreatePublicWarning({ incident_id: selectedIncident.id, alert_id: relatedAlert?.alert_id || null, region: selectedIncident.wilaya || null, message: msg, channel: "SMS" });
      if (res?.status !== "ok") throw new Error(res?.message || "Create failed");
      setMessage("");
      await loadWarnings(selectedIncident.id);
      setFeedback("Brouillon enregistrÃ© (backend).");
    } catch (e: any) { setFeedback(`Erreur: ${e?.message || e}`); }
    finally { setBusy(null); }
  };
  const doApprove = async (id: string) => {
    setBusy(`approve:${id}`); setFeedback(null);
    try {
      const res = await api.p3ApprovePublicWarning(id, { actor: "EOC_SUPERVISOR", note: "Approbation humaine EOC" });
      if (res?.status !== "ok") throw new Error(res?.message || "Approve failed");
      await loadWarnings(selectedId);
      setFeedback("Avertissement approuvÃ© (backend).");
    } catch (e: any) { setFeedback(`Erreur: ${e?.message || e}`); }
    finally { setBusy(null); }
  };
  const doBroadcast = async (id: string) => {
    setBusy(`broadcast:${id}`); setFeedback(null);
    try {
      const res = await api.p3BroadcastPublicWarning(id, { actor: "EOC_SUPERVISOR", channel: "SMS" });
      // backend blocks when not configured
      setFeedback(res?.message || (res?.status === 'ok' ? 'Diffusion enregistrÃ©e.' : String(res?.status)));
      await loadWarnings(selectedId);
    } catch (e: any) { setFeedback(`Erreur: ${e?.message || e}`); }
    finally { setBusy(null); }
  };

  return (
    <div className="page-content subpage-content authority-v2-page">
      <PageHeading
        eyebrow={t("authorityV2.eyebrow")}
        title={t("authorityV2.title")}
        description={t("authorityV2.description")}
        right={
          <div className="authority-v2-heading-actions">
            <span className="authority-v2-prototype-tag"><ShieldCheck size={13} />{t("authorityV2.prototype")}</span>
            {onOpenAlerts && <button type="button" className="secondary-button" onClick={onOpenAlerts}>{t("page.alerts.title")}</button>}
            <button type="button" className="secondary-button" onClick={() => void loadIncidents()} disabled={incidentsLoading}>
              <RefreshCw size={14} className={incidentsLoading ? "authority-v2-spin" : ""} />
              {t("authorityV2.refresh")}
            </button>
          </div>
        }
      />


      <div className="authority-v2-top-grid">
        <IncidentSelector results={filteredIncidents} selectedId={selectedId} query={query} filters={filters} statusOptions={STATUS_OPTIONS} wilayaOptions={wilayaOptions} severityOptions={SEVERITY_OPTIONS} totalCount={filteredIncidents.length} loading={incidentsLoading} error={incidentsError ? `${t("authorityV2.loadError")} ${incidentsError}` : null} onQueryChange={setQuery} onFiltersChange={setFilters} onSelect={(i) => { setSelectedId(i.id); setMessage(""); }} onRetry={() => void loadIncidents()} />
        {selectedIncident && selectedJurisdiction ? (
          <IncidentSummary incident={selectedIncident} jurisdiction={selectedJurisdiction} onValidation={() => { /* status shown from real incident */ }} />
        ) : (!incidentsLoading && <section className="panel authority-v2-empty-panel"><h2>{t("authorityV2.noIncidentSelected")}</h2><p>{t("authorityV2.noIncidentSelectedDesc")}</p></section>)}
      </div>

      {selectedIncident && selectedJurisdiction && report ? (
        <div className="authority-v2-middle-grid">
          <IncidentMap incident={selectedIncident} zone={zone} geofences={geofences} />
          <IncidentReportPreview report={report} incident={selectedIncident} jurisdiction={selectedJurisdiction} />
        </div>
      ) : null}

      <section className="authority-v2-coordination panel" style={{padding:16}}>
        <div className="authority-v2-section-heading">
          <div>
            <span className="authority-v2-eyebrow">Alerte publique (backend)</span>
            <h2>Brouillon / Approbation / Diffusion</h2>
            <p>Incident rÃ©el + alerte rÃ©elle. Approbation humaine requise. Diffusion bloquÃ©e si fournisseur non configurÃ©.</p>
          </div>
          <div className="authority-v2-coordination-status"><BellRing size={15} /><span>{selectedIncident ? selectedIncident.id : t("authorityV2.noIncidentSelected")}</span></div>
        </div>

        {selectedIncident ? (
          <div style={{display:'grid', gap:12}}>
            <div className="audit-item"><b>Incident:</b> {selectedIncident.id} {relatedAlert?.alert_id ? ` | Alerte: ${relatedAlert.alert_id}` : ' | Alerte: non associÃ©e'}</div>
            <label style={{display:'grid', gap:6}}>
              <span>Message (brouillon)</span>
              <textarea value={message} onChange={(e) => setMessage(e.target.value)} placeholder={draftMessage()} rows={5} style={{width:'100%'}} />
            </label>
            <div style={{display:'flex', gap:8, flexWrap:'wrap'}}>
              <button type="button" className="primary-button" onClick={doCreate} disabled={busy==='create' || !selectedIncident}><Send size={14} /> CrÃ©er brouillon</button>
              <span className="sample-tag">Fournisseur: {provider?.status || 'NOT_CONFIGURED'}</span>
              <span className="sample-tag">Aucun SMS rÃ©el envoyÃ©</span>
            </div>
            {feedback && <div className="audit-item"><b>{feedback}</b></div>}

            <div className="audit-list">
              <div className="audit-item"><b>Enregistrements (persistÃ©s backend)</b></div>
              {warnings.length === 0 ? <div className="audit-item"><span>Aucun brouillon.</span></div> : warnings.map((w) => (
                <div className="audit-item" key={w.warning_id} style={{display:'grid', gap:6}}>
                  <div><b>{w.warning_id}</b> â€” {w.status} â€” livraison: {w.delivery_status || 'N/A'} â€” provider: {w.provider_status || 'N/A'}</div>
                  <div style={{opacity:.85}}>{String(w.message || '').slice(0,160)}</div>
                  <div style={{display:'flex', gap:8, flexWrap:'wrap'}}>
                    <button type="button" className="secondary-button" disabled={busy===`approve:${w.warning_id}` || w.status === 'APPROVED'} onClick={() => doApprove(w.warning_id)}>Approuver (humain)</button>
                    <button type="button" className="secondary-button" disabled={busy===`broadcast:${w.warning_id}` || w.status !== 'APPROVED' || !provider?.configured} onClick={() => doBroadcast(w.warning_id)}>Diffuser</button>
                    {!provider?.configured && <span className="sample-tag">Broadcast dÃ©sactivÃ© (provider NOT_CONFIGURED)</span>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : <div className="authority-v2-empty-inline">{t("authorityV2.noIncidentSelectedDesc")}</div>}
      </section>
    </div>
  );
}

