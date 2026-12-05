import { Clock3, MapPin } from "lucide-react";
import { PriorityBadge } from "./PriorityBadge";
import type { Detection } from "../../types";
import { useI18n } from "../../i18n/I18nContext";

export function DetectionDetail({ item }: { item: Detection }) {
  const { t, tStatus } = useI18n();
  return <div className="detection-detail"><div className="detail-region"><span className="detail-pulse" /><div><b>{item.region}</b><small>{item.id}</small></div><PriorityBadge level={item.priority} /></div><div className="detail-coordinate"><MapPin size={13} />{item.coordinate[0].toFixed(3)}° N, {item.coordinate[1].toFixed(3)}° E</div><div className="detail-measurements"><div><span>FRP</span><b>{item.frp.toFixed(1)} <small>MW</small></b></div><div><span>Bright TI4</span><b>{item.brightness.toFixed(1)} <small>K</small></b></div><div><span>{t("detections.confidence")}</span><b>{item.confidence}</b></div><div><span>{t("detections.inputSource")}</span><b>{item.satellite}</b></div></div><div className="detail-time"><Clock3 size={13} />{t("detections.replayTime")} {item.acquired}<span>{t("detections.illustrative")}</span></div><div className="detail-disclaimer">{t("detections.illustrativeNote")}</div></div>;
}
