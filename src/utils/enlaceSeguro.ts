// Las URLs de noticias vienen de un feed de terceros: solo se enlazan las http(s),
// para que un `javascript:` o `data:` no llegue nunca a un href.
export const enlaceSeguro = (url?: string): string | undefined =>
  url && /^https?:\/\//i.test(url) ? url : undefined;
