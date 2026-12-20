import { useCallback, useEffect, useState } from 'react';
import { api } from './api/client';
import type { JobStats } from './types';
import { Layout, type NavPage } from './components/Layout';
import { JobDrawer } from './components/JobDrawer';
import { AddJobModal } from './components/AddJobModal';
import { OverviewPage } from './pages/OverviewPage';
import { PipelinePage } from './pages/PipelinePage';
import { ApprovalQueuePage } from './pages/ApprovalQueuePage';
import { ProfilePage } from './pages/ProfilePage';
import { SourcesPage } from './pages/SourcesPage';
import { SettingsPage } from './pages/SettingsPage';

const EMPTY_STATS: JobStats = {
  discovered: 0,
  shortlisted: 0,
  applying: 0,
  applied: 0,
  rejected: 0,
  interview: 0,
  archived: 0,
  total: 0,
  awaiting_approval: 0,
};

export function App() {
  const [page, setPage] = useState<NavPage>('overview');
  const [pipelineTab, setPipelineTab] = useState('discovered');
  const [stats, setStats] = useState<JobStats>(EMPTY_STATS);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [refreshToken, setRefreshToken] = useState(0);

  const refresh = useCallback(() => {
    api.getStats().then(setStats).catch(() => {});
    setRefreshToken((n) => n + 1);
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const navigate = (target: NavPage, initialStatus?: string) => {
    if (initialStatus) setPipelineTab(initialStatus);
    setPage(target);
  };

  return (
    <Layout active={page} onNavigate={(p) => navigate(p)} awaitingCount={stats.awaiting_approval}>
      {page === 'overview' && (
        <OverviewPage
          stats={stats}
          onRefresh={refresh}
          onNavigate={navigate}
          onOpenAddJob={() => setAddModalOpen(true)}
        />
      )}
      {page === 'pipeline' && (
        <PipelinePage
          initialStatus={pipelineTab}
          stats={stats}
          onSelectJob={(id) => setSelectedJobId(id)}
          onOpenAddJob={() => setAddModalOpen(true)}
          refreshToken={refreshToken}
        />
      )}
      {page === 'approvals' && <ApprovalQueuePage onChanged={refresh} />}
      {page === 'profile' && <ProfilePage />}
      {page === 'sources' && <SourcesPage onDiscovered={refresh} />}
      {page === 'settings' && <SettingsPage />}

      <JobDrawer
        jobId={selectedJobId}
        onClose={() => setSelectedJobId(null)}
        onChanged={refresh}
        onOpenApprovalQueue={() => {
          setSelectedJobId(null);
          setPage('approvals');
        }}
      />

      <AddJobModal open={addModalOpen} onClose={() => setAddModalOpen(false)} onAdded={refresh} />
    </Layout>
  );
}

export default App;
