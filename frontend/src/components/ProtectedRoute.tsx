import { Navigate } from 'react-router-dom';
import { isAuthed, getUser, logout } from '../lib/api';

const ProtectedRoute = ({ children }: { children: React.ReactNode }) => {
  if (!isAuthed()) {
    return <Navigate to="/login" replace />;
  }
  // Dashboard เป็นของครู/แอดมินเท่านั้น
  const user = getUser();
  if (user && user.role !== 'teacher' && user.role !== 'admin') {
    logout();
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
};

export default ProtectedRoute;
