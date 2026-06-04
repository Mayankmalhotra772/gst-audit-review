import { CheckCircle2, Clock, Flag } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ParagraphStatus } from "@/lib/types";

export function StatusBadge({ status }: { status: ParagraphStatus }) {
  if (status === "accepted") {
    return (
      <Badge variant="success">
        <CheckCircle2 className="size-3" /> Accepted
      </Badge>
    );
  }
  if (status === "reported") {
    return (
      <Badge variant="destructive">
        <Flag className="size-3" /> Flagged
      </Badge>
    );
  }
  return (
    <Badge variant="warning">
      <Clock className="size-3" /> Pending
    </Badge>
  );
}
