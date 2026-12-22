// FlixSyncTV viewer + distribution app routes. Only in REACT_APP_PRODUCT=viewer or combined builds.
import { Routes, Route, Navigate } from 'react-router-dom';
import ProfileSelector from '@/pages/ProfileSelector';
import ProfileManagement from '@/pages/ProfileManagement';
import ComingSoon from '@/pages/ComingSoon';
import LiveSports from '@/pages/LiveSports';
import ModerationDashboard from '@/pages/ModerationDashboard';
import FlixSyncTV from '@/pages/FlixSyncTV';
import ContentPlayer from '@/pages/ContentPlayer';
import AccountPage from '@/pages/AccountPage';
import AwardsHub from '@/pages/AwardsHub';
import SubscriptionPlans from '@/pages/SubscriptionPlans';
import PaymentResult from '@/pages/PaymentResult';
import TipCreator from '@/pages/TipCreator';
import CreatorTips from '@/pages/CreatorTips';
import { PanelVerseLibrary, PanelVerseSeriesDetail, PanelVerseReader } from '@/pages/PanelVerseLibrary';
import CineVersePlaza from '@/pages/CineVersePlaza';
import CineVerseTheater from '@/pages/CineVerseTheater';
import Destinations from '@/pages/ecosystem/Destinations';
import TitlePage from '@/pages/ecosystem/TitlePage';
import AfterDark from '@/pages/ecosystem/AfterDark';
import ViewerSafety from '@/pages/ecosystem/ViewerSafety';
import PublishingReview from '@/pages/ecosystem/PublishingReview';
import SiteBar from '@/pages/ecosystem/SiteBar';

function FlixSyncRoutes() {
  return (
    <>
    <SiteBar active="flixsync" />
    <Routes>
      <Route path="/" element={<FlixSyncTV />} />
      <Route path="/coming-soon" element={<ComingSoon />} />
      <Route path="/watch/:contentId" element={<ContentPlayer />} />
      <Route path="/livesports" element={<LiveSports />} />
      <Route path="/browse" element={<Destinations />} />
      <Route path="/browse/:destination" element={<Destinations />} />
      <Route path="/title/:titleId" element={<TitlePage />} />
      <Route path="/after-dark" element={<AfterDark />} />
    </Routes>
    </>
  );
}

const here = () => window.location.pathname + window.location.search;      // so a payment result survives signing in again
const toLogin = (to) => <Navigate to="/login" state={{ role: 'viewer', redirectTo: to }} />;

export default function viewerRoutes(user) {
  return [
    <Route key="lib" path="/library" element={<PanelVerseLibrary />} />,
    <Route key="lib2" path="/library/:slug" element={<PanelVerseSeriesDetail />} />,
    <Route key="lib3" path="/library/:slug/:number" element={<PanelVerseReader />} />,
    <Route key="cv" path="/cineverse" element={<CineVersePlaza />} />,
    <Route key="cv2" path="/cineverse/:slug" element={<CineVerseTheater />} />,
    <Route key="pr" path="/profiles" element={user ? <ProfileSelector /> : toLogin('/profiles')} />,
    <Route key="pm" path="/profiles/manage" element={user ? <ProfileManagement /> : toLogin('/profiles/manage')} />,
    <Route key="fs" path="/flixsync/*" element={user ? <FlixSyncRoutes /> : toLogin('/flixsync')} />,
    <Route key="acc" path="/account" element={user ? <AccountPage /> : toLogin('/account')} />,
    <Route key="safe" path="/account/safety" element={user ? <ViewerSafety /> : toLogin('/account/safety')} />,
    <Route key="mod" path="/admin/moderation" element={user?.role === 'admin' ? <ModerationDashboard /> : <Navigate to="/login" state={{ role: 'admin', redirectTo: '/admin/moderation' }} />} />,
    <Route key="pub" path="/admin/publishing" element={user?.role === 'admin' ? <PublishingReview /> : <Navigate to="/login" state={{ role: 'admin', redirectTo: '/admin/publishing' }} />} />,
    <Route key="aw" path="/awards" element={<AwardsHub />} />,
    <Route key="sub" path="/subscribe" element={<SubscriptionPlans />} />,
    <Route key="payok" path="/payment/success" element={user ? <PaymentResult outcome="success" /> : toLogin(here())} />,
    <Route key="payno" path="/payment/cancel" element={user ? <PaymentResult outcome="cancel" /> : toLogin(here())} />,
    <Route key="tip" path="/tip" element={user ? <TipCreator /> : toLogin(here())} />,
    <Route key="tip2" path="/tip/:creatorId" element={user ? <TipCreator /> : toLogin(here())} />,
    <Route key="tips" path="/account/tips" element={user?.role === 'creator' || user?.role === 'admin' ? <CreatorTips /> : toLogin('/account/tips')} />,
  ];
}
