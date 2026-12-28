import { DiscoverView } from "./DiscoverView";
import type {
  ConnectorHealth,
  ListingStatus,
  NormalizedOpportunity,
  OpportunityFilters,
} from "../types";

interface SavedViewProps {
  opportunities: NormalizedOpportunity[];
  total: number;
  selectedId: string | null;
  onSelect: (id: string) => void;
  filters: OpportunityFilters;
  onFiltersChange: (next: OpportunityFilters) => void;
  sources: ConnectorHealth[];
  resumesRefreshKey?: number;
  loading: boolean;
  error: string | null;
  updatingId: string | null;
  onUpdateLifecycle: (
    id: string,
    status: Extract<ListingStatus, "active" | "saved" | "dismissed">,
  ) => void;
  onOpenImport: () => void;
  onRunDiscovery: () => void;
  runningDiscovery: boolean;
  onPrepareApplication: (opp: NormalizedOpportunity, initialResumeId?: string) => void;
}

export function SavedView(props: SavedViewProps) {
  return (
    <DiscoverView
      mode="saved"
      {...props}
      lastRunBanner={null}
      onDismissBanner={() => {}}
    />
  );
}
