import type { ReactNode } from "react";

export function PageHeading({ eyebrow, title, description, right }: {
  eyebrow: string;
  title: string;
  description: string;
  right?: ReactNode;
}) {
  return <div className="page-heading"><div><div className="section-eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{right && <div className="heading-actions">{right}</div>}</div>;
}
