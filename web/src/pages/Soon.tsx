import type { NavItem } from "../nav";
import { PageHead } from "../Shell";
import { useApp } from "../state";

export function Soon({ item }: { item: NavItem }) {
  const { t } = useApp();
  return (
    <div className="fade">
      <PageHead crumbs={[t("nav_home"), t(item.label)]} title={t(item.label)} sentence={t("stage_soon", { n: item.stage })} />
    </div>
  );
}

export function NotFound() {
  const { t } = useApp();
  return (
    <div className="fade">
      <PageHead crumbs={[t("nav_home"), "404"]} title="404" sentence={t("not_found_page")} />
    </div>
  );
}
