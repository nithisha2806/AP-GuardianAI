import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, Edit3, ZoomIn, ZoomOut } from 'lucide-react';
import { api } from '../api/client';

export interface ExtractedFieldItem {
  id: string;
  field_name: string;
  field_value: string;
  page_number: number;
  bbox_x: number | null;
  bbox_y: number | null;
  bbox_w: number | null;
  bbox_h: number | null;
  location_status: string;
  confidence: number;
  extraction_method: string;
  verified_by_human: boolean;
}

interface Props {
  document: {
    id: string;
    title: string;
    doc_type: string;
    page_count: number;
    vlm_provider_used?: string;
    prompt_injection_detected?: boolean;
    prompt_injection_notes?: string;
    fields: ExtractedFieldItem[];
  };
  selectedFieldId?: string | null;
  onSelectField?: (field: ExtractedFieldItem) => void;
  onFieldCorrected?: () => void;
}

export const DocumentBBoxViewer: React.FC<Props> = ({
  document,
  selectedFieldId,
  onSelectField,
  onFieldCorrected,
}) => {
  const [page, setPage] = useState(1);
  const [zoom, setZoom] = useState(1);
  const [editingField, setEditingField] = useState<ExtractedFieldItem | null>(null);
  const [newVal, setNewVal] = useState('');
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);

  const pageFields = (document.fields || []).filter((f) => f.page_number === page);
  const maxPages = Math.max(1, document.page_count || 1);

  const handleSaveCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingField || !newVal.trim() || !reason.trim()) return;
    setSaving(true);
    try {
      await api.correctField(editingField.id, {
        new_value: newVal.trim(),
        corrected_by: 'Priya Sharma (AP Manager)',
        reason: reason.trim(),
      });
      setEditingField(null);
      setNewVal('');
      setReason('');
      onFieldCorrected?.();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex flex-col h-full card-surface rounded-xl overflow-hidden">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 muted-surface">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 text-[11px] font-semibold rounded bg-blue-600/15 text-blue-600 dark:text-blue-400">
              {document.doc_type}
            </span>
            <h3 className="text-sm font-semibold truncate">{document.title}</h3>
          </div>
          <p className="text-[11px] text-muted">
            Extractor: {document.vlm_provider_used || 'Docling/PyMuPDF/RapidOCR'} • {pageFields.length} grounded region(s)
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.15).toFixed(2)))}
            className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700"
            title="Zoom out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="text-xs font-mono w-12 text-center">{Math.round(zoom * 100)}%</span>
          <button
            onClick={() => setZoom((z) => Math.min(2.0, +(z + 0.15).toFixed(2)))}
            className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700"
            title="Zoom in"
          >
            <ZoomIn className="w-4 h-4" />
          </button>

          <div className="h-4 w-px bg-slate-300 dark:bg-slate-700 mx-1" />

          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="p-1.5 rounded-lg disabled:opacity-40 hover:bg-slate-200 dark:hover:bg-slate-700"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <span className="text-xs font-mono">
            {page}/{maxPages}
          </span>
          <button
            disabled={page >= maxPages}
            onClick={() => setPage((p) => Math.min(maxPages, p + 1))}
            className="p-1.5 rounded-lg disabled:opacity-40 hover:bg-slate-200 dark:hover:bg-slate-700"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>

      {document.prompt_injection_detected && (
        <div className="px-4 py-2 bg-rose-500/10 border-b border-rose-500/30 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{document.prompt_injection_notes}</span>
        </div>
      )}

      {/* Canvas + Coordinate Overlay */}
      <div className="flex-1 overflow-auto p-4 bg-slate-100 dark:bg-slate-950/60 flex justify-center">
        <div
          className="relative inline-block shadow-xl border border-slate-300 dark:border-slate-700 bg-white origin-top-left"
          style={{ width: `${Math.round(560 * zoom)}px` }}
        >
          <img
            src={`/api/v1/documents/${document.id}/page/${page}.png`}
            alt={document.title}
            className="w-full h-auto block select-none"
          />

          {/* Real Bounding Boxes */}
          {pageFields.map((f) => {
            if (f.location_status !== 'VERIFIED_COORDINATES' || f.bbox_x === null || f.bbox_y === null || f.bbox_w === null || f.bbox_h === null) {
              return null;
            }
            const isSelected = selectedFieldId === f.id;
            const isCritical =
              f.field_name.includes('damaged') ||
              f.field_name.includes('handwritten') ||
              f.field_name.includes('unit_price') ||
              f.field_name.includes('bank') ||
              f.field_name.includes('clause');
            const colorClass = isSelected
              ? 'border-amber-500 bg-amber-400/25 ring-2 ring-amber-400'
              : isCritical
              ? 'border-rose-500 bg-rose-500/15 hover:bg-rose-500/25'
              : 'border-blue-500 bg-blue-500/10 hover:bg-blue-500/20';

            return (
              <button
                key={f.id}
                type="button"
                onClick={() => onSelectField?.(f)}
                title={`${f.field_name}: ${f.field_value} (${Math.round(f.confidence * 100)}% conf)`}
                className={`absolute border-2 rounded-sm transition-all cursor-pointer group ${colorClass}`}
                style={{
                  left: `${f.bbox_x * 100}%`,
                  top: `${f.bbox_y * 100}%`,
                  width: `${f.bbox_w * 100}%`,
                  height: `${f.bbox_h * 100}%`,
                }}
              >
                <span className="hidden group-hover:block absolute -top-6 left-0 whitespace-nowrap px-1.5 py-0.5 text-[10px] font-semibold rounded bg-slate-900 text-white shadow z-20">
                  {f.field_name}: {f.field_value.slice(0, 42)}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Extracted Fields Strip */}
      <div className="max-h-48 overflow-y-auto border-t border-slate-200 dark:border-slate-800 p-3 space-y-1.5">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-muted mb-1">
          Coordinate-Grounded Extracted Fields ({document.fields?.length || 0})
        </div>
        {(document.fields || []).map((f) => (
          <div
            key={f.id}
            onClick={() => {
              setPage(f.page_number);
              onSelectField?.(f);
            }}
            className={`flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg text-xs cursor-pointer border transition ${
              selectedFieldId === f.id
                ? 'border-amber-500 bg-amber-500/10'
                : 'border-transparent hover:border-slate-300 dark:hover:border-slate-700 muted-surface'
            }`}
          >
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5">
                <span className="font-mono font-semibold text-blue-600 dark:text-blue-400">{f.field_name}</span>
                <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-200 dark:bg-slate-800">p.{f.page_number}</span>
                {f.location_status === 'VERIFIED_COORDINATES' ? (
                  <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-medium">BBox Verified</span>
                ) : (
                  <span className="text-[10px] text-amber-600 dark:text-amber-400 font-medium">Manual Review Location</span>
                )}
                {f.verified_by_human && (
                  <span className="inline-flex items-center gap-0.5 text-[10px] text-emerald-600 dark:text-emerald-400">
                    <CheckCircle2 className="w-3 h-3" /> Verified
                  </span>
                )}
              </div>
              <div className="truncate font-medium mt-0.5">{f.field_value}</div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <span className="text-[11px] font-mono text-muted">{Math.round(f.confidence * 100)}%</span>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setEditingField(f);
                  setNewVal(f.field_value);
                }}
                className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-700"
                title="Correct extracted value (audit logged)"
              >
                <Edit3 className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Traceable Field Correction Modal */}
      {editingField && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={handleSaveCorrection} className="card-surface rounded-xl p-5 w-full max-w-md space-y-3 shadow-2xl">
            <h4 className="font-semibold text-sm">Correct Extracted Field: {editingField.field_name}</h4>
            <p className="text-xs text-muted">Original extracted value: <span className="font-mono">{editingField.field_value}</span></p>
            <div>
              <label className="block text-xs font-medium mb-1">Verified Value</label>
              <input
                value={newVal}
                onChange={(e) => setNewVal(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Audit Reason (Mandatory)</label>
              <input
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Confirmed handwritten quantity from warehouse scan"
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingField(null)} className="px-3 py-1.5 text-xs rounded-lg border border-slate-300 dark:border-slate-700">
                Cancel
              </button>
              <button disabled={saving} type="submit" className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-blue-600 text-white hover:bg-blue-700">
                {saving ? 'Saving...' : 'Save Verified Correction'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
