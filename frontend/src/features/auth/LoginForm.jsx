import { useState } from 'react';
import { RefreshCw, User, Lock, Eye, EyeOff, AlertCircle, ArrowRight } from 'lucide-react';
import SwampBackground from './SwampBackground';
import loginBgVideo from '../../assets/login-bg.mp4';
import loginPoster from '../../assets/login-poster.jpg';

/**
 * Pantalla de acceso. Solo presentación: el envío de credenciales lo resuelve `onSubmit` (useAuth).
 */
export default function LoginForm({ loginData, setLoginData, loginError, loginLoading, onSubmit }) {
  const [verClave, setVerClave] = useState(false);
  const [mayusculas, setMayusculas] = useState(false);

  const detectarMayusculas = (e) => setMayusculas(Boolean(e.getModifierState?.('CapsLock')));

  return (
    <div className="login-page">
      <SwampBackground />

      <main className="glass login-card animate-in">
        <div className="login-head">
          <div className="login-mascot-circle">
            <video src={loginBgVideo} poster={loginPoster} autoPlay loop muted playsInline aria-hidden="true" />
          </div>
          <span className="login-brand">
            <span className="login-brand-logo">VG</span> Visor de Gestiones
          </span>
          <h1 className="login-title">Bienvenido</h1>
          <p className="login-subtitle">Ingresa tus credenciales para continuar</p>
        </div>

        <form onSubmit={onSubmit} className="login-form">
          <div className="login-field">
            <label htmlFor="login-username">Usuario</label>
            <div className="login-input-wrap">
              <User size={18} aria-hidden="true" />
              <input
                id="login-username"
                type="text"
                placeholder="Tu usuario"
                required
                autoComplete="username"
                autoFocus
                value={loginData.username}
                onChange={(e) => setLoginData({ ...loginData, username: e.target.value })}
                aria-invalid={Boolean(loginError)}
                className="login-input"
              />
            </div>
          </div>

          <div className="login-field">
            <label htmlFor="login-password">Contraseña</label>
            <div className="login-input-wrap">
              <Lock size={18} aria-hidden="true" />
              <input
                id="login-password"
                type={verClave ? 'text' : 'password'}
                placeholder="••••••••"
                required
                autoComplete="current-password"
                value={loginData.password}
                onChange={(e) => setLoginData({ ...loginData, password: e.target.value })}
                onKeyUp={detectarMayusculas}
                onKeyDown={detectarMayusculas}
                onBlur={() => setMayusculas(false)}
                aria-invalid={Boolean(loginError)}
                className="login-input login-input--clave"
              />
              <button
                type="button"
                className="login-ver-clave"
                onClick={() => setVerClave((v) => !v)}
                aria-label={verClave ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                aria-pressed={verClave}
                title={verClave ? 'Ocultar contraseña' : 'Mostrar contraseña'}
              >
                {verClave ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {mayusculas && <p className="login-aviso">Bloq Mayús está activado</p>}
          </div>

          {loginError && (
            <div className="login-error animate-in" role="alert">
              <AlertCircle size={16} className="shrink-0" />
              {loginError}
            </div>
          )}

          <button type="submit" disabled={loginLoading} className="btn-primary login-submit">
            {loginLoading ? (
              <>
                <RefreshCw size={18} className="animate-spin" /> Ingresando…
              </>
            ) : (
              <>
                Ingresar <ArrowRight size={18} />
              </>
            )}
          </button>
        </form>

        <p className="login-footer">Desarrollado por Shoshan-anjo</p>
      </main>
    </div>
  );
}
