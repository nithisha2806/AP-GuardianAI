import React, { useEffect, useState } from 'react';
import { FileUp, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import { DocumentBBoxViewer, type ExtractedFieldItem } from '../components/DocumentBBoxViewer';

export const DocumentsPage: React.FC = () => {
  const [docs, setDocs] = useState<any[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<any>(null);
  const [selectedField, setSelectedField] = useState<ExtractedFieldItem | null>(null);
  const [uploading, setUploading] = useState(false);

  const loadList = async () => {
    const list = await api.getDocuments();
    setDocs(list);
    if (list.length > 0 && !selectedDoc) {
      const full = await api.getDocument(list[0].id);
      setSelectedDoc(full);
    }
  };

  useEffect(() => {
    loadList();
  }, []);

  const selectDoc = async (id: string) => {
    const full = await api.getDocument(id);
    setSelectedDoc(full);
    setSelectedField(null);
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('doc_type', file.name.toLowerCase().includes('grn') ? 'GRN' : 'INVOICE');
      const res = await api.uploadDocument(fd);
      await loadList();
      await selectDoc(res.document.id);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">Invoice & GRN Document Intelligence</h1>
          <p className="text-xs text-muted">
            Multimodal extraction with Docling, PyMuPDF, RapidOCR & swappable Gemini/Qwen2.5-VL adapters — grounded to real document coordinates.
          </p>
        </div>

        <label className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold cursor-pointer">
          <FileUp className="w-4 h-4" />
          {uploading ? 'Extracting...' : 'Upload PDF / Scanned GRN Image'}
          <input type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={handleUpload} className="hidden" />
        </label>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 card-surface rounded-xl p-3 space-y-2 max-h-[740px] overflow-y-auto">
          {docs.map((d) => (
            <div
              key={d.id}
              onClick={() => selectDoc(d.id)}
              className={`p-3 rounded-lg cursor-pointer text-xs border transition ${
                selectedDoc?.id === d.id
                  ? 'border-blue-500 bg-blue-500/10'
                  : 'border-transparent muted-surface hover:border-slate-400/40'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold text-blue-500">{d.id}</span>
                <span className="px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-800 text-[10px]">{d.doc_type}</span>
              </div>
              <div className="font-medium mt-1">{d.title}</div>
              <div className="text-[11px] text-muted mt-1">{d.field_count} extracted field(s) • {d.vlm_provider_used}</div>
            </div>
          ))}
        </div>

        <div className="lg:col-span-8 min-h-[720px] flex flex-col gap-2">
          {selectedDoc && (
            <>
              <div className="flex justify-end">
                <button
                  onClick={async () => {
                    await api.reextractDocument(selectedDoc.id);
                    await selectDoc(selectedDoc.id);
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg card-surface text-xs font-semibold hover:opacity-80"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Re-run Multimodal Extraction
                </button>
              </div>
              <DocumentBBoxViewer
                document={selectedDoc}
                selectedFieldId={selectedField?.id}
                onSelectField={setSelectedField}
                onFieldCorrected={() => selectDoc(selectedDoc.id)}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
};
