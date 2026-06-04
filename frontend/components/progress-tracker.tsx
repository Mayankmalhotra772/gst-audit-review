"use client";
import { motion } from "framer-motion";
import { CheckCircle2, Clock, Flag, ListChecks } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import type { Counts } from "@/lib/types";

function Stat({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  tone: string;
}) {
  return (
    <div className="flex items-center gap-3">
      <div className={`flex size-9 items-center justify-center rounded-lg ${tone}`}>{icon}</div>
      <div>
        <div className="text-2xl font-semibold leading-none tabular-nums">{value}</div>
        <div className="mt-1 text-xs text-muted-foreground">{label}</div>
      </div>
    </div>
  );
}

export function ProgressTracker({ counts }: { counts: Counts }) {
  const pct = counts.total ? Math.round((counts.accepted / counts.total) * 100) : 0;
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center justify-between gap-6">
        <Stat
          icon={<ListChecks className="size-4" />}
          label="Total paragraphs"
          value={counts.total}
          tone="bg-primary/10 text-primary"
        />
        <Stat
          icon={<CheckCircle2 className="size-4" />}
          label="Approved"
          value={counts.accepted}
          tone="bg-success/15 text-success"
        />
        {counts.reported > 0 && (
          <Stat
            icon={<Flag className="size-4" />}
            label="Flagged"
            value={counts.reported}
            tone="bg-destructive/15 text-destructive"
          />
        )}
        <Stat
          icon={<Clock className="size-4" />}
          label="Pending"
          value={counts.pending}
          tone="bg-warning/15 text-warning"
        />
        <div className="flex min-w-[180px] flex-1 flex-col gap-2">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>Review progress</span>
            <motion.span key={pct} className="font-medium text-foreground tabular-nums">
              {pct}%
            </motion.span>
          </div>
          <Progress value={pct} barClassName={pct === 100 ? "bg-success" : "bg-primary"} />
        </div>
      </div>
    </Card>
  );
}
