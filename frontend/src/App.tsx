import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { DemoPresenterProvider } from './context/DemoPresenterContext';
import { Layout } from './components/Layout';
import { ApprovalCentrePage } from './pages/ApprovalCentrePage';
import { DocumentsPage } from './pages/DocumentsPage';
import { ExecutiveDashboard } from './pages/ExecutiveDashboard';
import { FraudCentrePage } from './pages/FraudCentrePage';
import { GraphPage } from './pages/GraphPage';
import { InvestigationWorkspace } from './pages/InvestigationWorkspace';
import { JudgeDemoPage } from './pages/JudgeDemoPage';
import { MemoryExplorerPage } from './pages/MemoryExplorerPage';
import {
  AnalyticsPage,
  ContractsPage,
  ExceptionsPage,
  ForensicsPage,
  McpActivityPage,
  PaymentsPage,
  PoliciesPage,
  SettingsPage,
  TimelinePage,
  VendorsPage,
} from './pages/OperationsPages';
import { VoiceCentrePage } from './pages/VoiceCentrePage';

export function App() {
  return (
    <BrowserRouter>
      <DemoPresenterProvider>
        <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<ExecutiveDashboard />} />
          <Route path="demo" element={<JudgeDemoPage />} />
          <Route path="investigate" element={<InvestigationWorkspace />} />
          <Route path="investigate/:invoiceId" element={<InvestigationWorkspace />} />
          <Route path="documents" element={<DocumentsPage />} />
          <Route path="timeline" element={<TimelinePage />} />
          <Route path="mcp" element={<McpActivityPage />} />
          <Route path="exceptions" element={<ExceptionsPage />} />
          <Route path="approvals" element={<ApprovalCentrePage />} />
          <Route path="fraud" element={<FraudCentrePage />} />
          <Route path="graph" element={<GraphPage />} />
          <Route path="memory" element={<MemoryExplorerPage />} />
          <Route path="vendors" element={<VendorsPage />} />
          <Route path="contracts" element={<ContractsPage />} />
          <Route path="voice" element={<VoiceCentrePage />} />
          <Route path="payments" element={<PaymentsPage />} />
          <Route path="forensics" element={<ForensicsPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="policies" element={<PoliciesPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
      </Routes>
      </DemoPresenterProvider>
    </BrowserRouter>
  );
}

export default App;
