import type { ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import { navigationItems } from '../data/concepts';
import { BrandMark } from './BrandMark';

type ShellProps = {
  children: ReactNode;
};

export function Shell({ children }: ShellProps) {
  return (
    <>
      <header className="site-header">
        <div className="brand">
          <BrandMark />
          <span>Interaction Lab</span>
        </div>
        <span className="head-note">AI Engineering</span>
      </header>

      <nav className="primary-nav" aria-label="Navegação principal">
        {navigationItems.map((item) => (
          <NavLink
            end={item.path === '/'}
            key={item.path}
            to={item.path}
            className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
          >
            {item.title}
          </NavLink>
        ))}
      </nav>

      {children}

      <footer className="site-footer">
        <span>Python · FastAPI · Ollama</span>
        <span>Qwen · Referência visual</span>
      </footer>
    </>
  );
}
