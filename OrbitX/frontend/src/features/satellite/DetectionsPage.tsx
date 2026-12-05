import { useEffect, useMemo, useState } from "react";
import { Database, Search } from "lucide-react";
import { PageHeading } from "../../components/layout/PageHeading";
import { DetectionsTable } from "../../components/incidents/DetectionsTable";
import { api } from "../../services/api";
import type { Detection, Priority } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

function toPriority(conf?: string | null, frp?: number | null): Priority {
  const c = (conf || "").toLowerCase();
  if (c.includes("high") || (frp ?? 0) >= 30) return "High";
  if (c.includes("nominal") || c.includes("medium") || (frp ?? 0) >= 10) return "Medium";
  if (c.includes("low")) return "Low";
  return "Medium";
}

export function DetectionsPage({ onSelect }: { onSelect: (item: Detection) => void }) {
  const { t } = useI18n();
  const [query, setQuery] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("All priorities");
  const [rows, setRows] = useState<Detection[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "unavailable">("loading");

  useEffect(() => {
    api.firms(200).then((res) => {
      const items = (res?.items || []).map((d: any, i: number) => ({
        id: d.id || `FIRMS-${i + 1}`,
        region: d.admin_area || d.source || "Algeria",
        coordinate: [Number(d.latitude), Number(d.longitude)] as [number, number],
        satellite: d.source || "FIRMS",
        source: d.source || "FIRMS",
        sourceDataset: d.source_file || d.source || "FIRMS",
        sourceRowNumber: d.source_row_number,
        frp: Number(d.frp_mw ?? 0),
        confidence: d.confidence_label || "Unknown",
        brightness: Number(d.brightness ?? d.bright_ti4 ?? 0),
        acquired: d.acq_datetime_utc || "-",
        priority: toPriority(d.confidence_label, d.frp_mw),
      }));
      setRows(items);
      setStatus("ready");
    }).catch(() => { setStatus("unavailable"); });
  }, []);

  const visible = useMemo(() => rows.filter((item) => {
    const matchQuery = (item.id + " " + item.region + " " + item.satellite).toLowerCase().includes(query.toLowerCase());
    return matchQuery && (priorityFilter === "All priorities" || item.priority === priorityFilter);
  }), [query, priorityFilter, rows]);

  return <div className="page-content subpage-content"><PageHeading eyebrow={t("page.detections.eyebrow")} title={t("page.detections.title")} description="" /><div className="panel detections-full-panel"><div className="table-toolbar"><label className="search-control"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("detections.search")} /></label><select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}><option value="All priorities">{t("detections.allPriorities")}</option><option value="High">{t("detections.high")}</option><option value="Medium">{t("detections.medium")}</option><option value="Low">{t("detections.low")}</option></select><span className="table-result-count">{visible.length} / {rows.length} {t("common.records")}</span></div><DetectionsTable rows={visible} onSelect={onSelect} /><div className="table-bottom-note"><Database size={13} />{status === "unavailable" ? t("detections.unavailable") : t("detections.loaded")}</div></div></div>;
}
