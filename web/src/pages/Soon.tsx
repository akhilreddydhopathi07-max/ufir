import { Link } from "react-router-dom";
import { PageHead } from "../Shell";
import { useApp } from "../state";

/** Any address the app does not have. */
export function NotFound() {
  const { t } = useApp();
  return (
    <div className="fade">
      <PageHead crumbs={[t("nav_home"), t("nf_title")]} title={t("nf_title")} sentence={t("not_found_page")} />
      <div className="alert" id="not-found">{t("nf_help")} <Link to="/">{t("nf_home")}</Link></div>
    </div>
  );
}
