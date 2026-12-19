import React from 'react';
import { CheckCircle2, Clock, PauseCircle, Slash } from 'lucide-react';

interface Props {
  timeline?: Array<{ step: string; agent: string; title: string }>;
  status?: string;
  mode?: string;
}

const PIPELINE_STEPS = [
  { step: 'document_extraction', label: '1. Document VLM/OCR' },
  { step: 'mcp_retrieval', label: '2. FastMCP ERP' },
  { step: 'financial_validation', label: '3. 3-Way Match' },
  { step: 'vendor_intelligence', label: '4. BEC & Bank' },
  { step: 'hindsight_recall', label: '5. Hindsight Recall' },
  { step: 'graph_relationship_analysis', label: '6. Neo4j GraphRAG' },
  { step: 'risk_assessment', label: '7. Risk & Forensics' },
  { step: 'resolution_proposal', label: '8. Proposal' },
  { step: 'human_approval_interrupt', label: '9. HITL Interrupt' },
  { step: 'verified_action', label: '10. Verified Action' },
  { step: 'hindsight_retention', label: '11. Hindsight Retain' },
  { step: 'audit_update', label: '12. Forensic Audit' },
];

export const LangGraphFlowDiagram: React.FC<Props> = ({ timeline = [], status = '', mode = 'STANDARD' }) => {
  const executedSteps = new Set(timeline.map((t) => t.step));
  const resumed = executedSteps.has('human_resumed');

  return (
    <div className="card-surface rounded-xl p-4 space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="font-semibold">Live LangGraph Execution Pipeline</div>
        <div className="flex items-center gap-3 text-[11px] text-muted">
          <span className="inline-flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-emerald-500" /> Executed</span>
          <span className="inline-flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-amber-500" /> Paused (Checkpoint)</span>
          <span className="inline-flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-slate-500" /> Pending / Skipped</span>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
        {PIPELINE_STEPS.map((node) => {
          const isMemoryNode = node.step === 'hindsight_recall' || node.step === 'hindsight_retention';
          const skippedNoMem = mode === 'NO_MEMORY' && isMemoryNode;
          const isHitlPause = node.step === 'human_approval_interrupt' && status === 'WAITING_HUMAN' && !resumed;
          const isDone = executedSteps.has(node.step) && !isHitlPause && !skippedNoMem;

          return (
            <div
              key={node.step}
              className={`px-2.5 py-2 rounded-lg border text-[11px] font-medium flex items-center gap-1.5 transition ${
                isHitlPause
                  ? 'border-amber-500 bg-amber-500/15 text-amber-500 animate-pulse'
                  : isDone
                  ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-500'
                  : skippedNoMem
                  ? 'border-slate-500/30 bg-slate-500/10 text-muted line-through'
                  : 'border-slate-200 dark:border-slate-800 muted-surface text-muted'
              }`}
            >
              {isHitlPause ? (
                <PauseCircle className="w-3.5 h-3.5 shrink-0" />
              ) : isDone ? (
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
              ) : skippedNoMem ? (
                <Slash className="w-3.5 h-3.5 shrink-0" />
              ) : (
                <Clock className="w-3.5 h-3.5 shrink-0 opacity-50" />
              )}
              <span className="truncate">{node.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
