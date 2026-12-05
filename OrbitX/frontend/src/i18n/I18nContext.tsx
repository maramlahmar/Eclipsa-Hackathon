import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { translations, type Lang } from "./translations";

type I18nValue = {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: string) => string;
  tStatus: (value: string | null | undefined) => string;
  dir: "ltr" | "rtl";
};

const I18nContext = createContext<I18nValue | null>(null);

const statusMap: Record<string, {fr:string; ar:string}> = {
  "High": {fr:"ÉLEVÉ", ar:"مرتفع"}, "HIGH": {fr:"ÉLEVÉ", ar:"مرتفع"},
  "Medium": {fr:"MOYEN", ar:"متوسط"}, "MEDIUM": {fr:"MOYEN", ar:"متوسط"},
  "Low": {fr:"FAIBLE", ar:"منخفض"}, "LOW": {fr:"FAIBLE", ar:"منخفض"},
  "Critical": {fr:"CRITIQUE", ar:"حرج"}, "CRITICAL": {fr:"CRITIQUE", ar:"حرج"},
  "Active": {fr:"ACTIF", ar:"نشط"}, "ACTIVE": {fr:"ACTIF", ar:"نشط"},
  "Pending": {fr:"EN ATTENTE", ar:"قيد الانتظار"}, "PENDING": {fr:"EN ATTENTE", ar:"قيد الانتظار"},
  "Sent": {fr:"Envoyé", ar:"مرسل"}, "Acknowledged": {fr:"Accusé réception", ar:"تم الاستلام"},
  "Failed": {fr:"Échec", ar:"فشل"}, "FAILED": {fr:"ÉCHEC", ar:"فشل"},
  "Detected": {fr:"Détecté", ar:"مرصود"},
  "Under Verification": {fr:"Sous vérification", ar:"قيد التحقق"},
  "Confirmed": {fr:"Confirmé", ar:"مؤكد"},
  "False Positive": {fr:"Faux positif", ar:"إنذار كاذب"},
  "Resolved": {fr:"Résolu", ar:"محلول"},
  "Not Issued": {fr:"Non émis", ar:"غير صادر"}, "Pending Approval": {fr:"En attente d'approbation", ar:"بانتظار الموافقة"},
  "Approved": {fr:"Approuvé", ar:"موافق عليه"}, "Broadcast": {fr:"Diffusé", ar:"تم البث"},

  "Completed": {fr:"TERMINÉ", ar:"مكتمل"}, "COMPLETED": {fr:"TERMINÉ", ar:"مكتمل"},
  "GO": {fr:"GO", ar:"GO"}, "NO-GO": {fr:"NO-GO", ar:"NO-GO"}, "NO_GO": {fr:"NO-GO", ar:"NO-GO"},
  "CONDITIONAL": {fr:"CONDITIONNEL", ar:"مشروط"},
  "APPROVED": {fr:"APPROUVÉ", ar:"موافق عليه"}, "REJECTED": {fr:"REJETÉ", ar:"مرفوض"},
  "READY": {fr:"PRÊT", ar:"جاهز"}, "UNAVAILABLE": {fr:"INDISPONIBLE", ar:"غير متاح"}, "UNKNOWN": {fr:"INCONNU", ar:"غير معروف"},
  "SIMULATED": {fr:"SIMULÉ", ar:"محاكاة"}, "ILLUSTRATIVE": {fr:"ILLUSTRATIF", ar:"توضيحي"},
  "PLANNED": {fr:"PLANIFIÉ", ar:"مخطط"}, "REAL": {fr:"RÉEL", ar:"حقيقي"},
  "NEW": {fr:"NOUVEAU", ar:"جديد"},
  "ESCALATION": {fr:"ESCALADE", ar:"تصعيد"}, "THREAT": {fr:"MENACE", ar:"تهديد"},
  "URGENT": {fr:"URGENT", ar:"عاجل"},
  "EXPANSION": {fr:"EXTENSION", ar:"توسع"},
  "IN_FLIGHT": {fr:"EN VOL", ar:"في الجو"}, "IN FLIGHT": {fr:"EN VOL", ar:"في الجو"},
  "IN_PROGRESS": {fr:"EN COURS", ar:"قيد التنفيذ"}, "IN PROGRESS": {fr:"EN COURS", ar:"قيد التنفيذ"},
  "undetermined": {fr:"indéterminé", ar:"غير محدد"},
  "generated": {fr:"généré", ar:"تم الإنشاء"}, "nominal": {fr:"nominal", ar:"اسمي"}, "Nominal": {fr:"Nominal", ar:"اسمي"},
};


export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => (localStorage.getItem("vigifeu_lang") as Lang) || "fr");

  const setLang = (next: Lang) => {
    setLangState(next);
    localStorage.setItem("vigifeu_lang", next);
  };

  useEffect(() => {
    const dir = lang === "ar" ? "rtl" : "ltr";
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
    document.body.dir = dir;
    document.title = lang === "ar" ? "VIGIFEU DZ - نظام إدارة حرائق الغابات" : "VIGIFEU DZ - Centre opérationnel de gestion des incendies";
  }, [lang]);

  const value = useMemo<I18nValue>(() => ({
    lang,
    setLang,
    dir: lang === "ar" ? "rtl" : "ltr",
    t: (key: string) => {
      const v = (translations[lang] as any)[key] ?? (translations.fr as any)[key];
      if (v == null) {
        if (import.meta.env?.DEV) console.warn(`[i18n] missing key: ${key} (${lang})`);
        return key;
      }
      return v;
    },
    tStatus: (value: string | null | undefined) => {
      const raw = String(value ?? '').trim();
      if (!raw) return raw;
      const mapped = statusMap[raw] || statusMap[raw.toUpperCase()] || statusMap[raw.toLowerCase()];
      if (mapped) return (mapped as any)[lang] || mapped.fr;
      return raw;
    },
  }), [lang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}
