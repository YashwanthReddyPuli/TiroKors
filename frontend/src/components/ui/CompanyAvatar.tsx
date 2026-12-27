import { getCompanyInitials } from "../../utils";

export function CompanyAvatar({ company }: { company: string }) {
  return (
    <span className="company-avatar" aria-hidden="true">
      {getCompanyInitials(company)}
    </span>
  );
}
