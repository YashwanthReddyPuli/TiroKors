import { getCompanyInitials } from "../../utils";

export function CompanyAvatar({ company }: { company: string }) {
  const tone = Array.from(company.toLowerCase()).reduce(
    (n, ch) => (n * 31 + ch.charCodeAt(0)) % 7,
    0,
  );
  return (
    <span className="company-avatar" data-tone={tone} aria-hidden="true">
      {getCompanyInitials(company)}
    </span>
  );
}
