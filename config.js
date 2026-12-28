// Zugang zum Routendienst. Ohne Schlüssel nutzt der Planer OSRM, mit Schlüssel TomTom.
// Der Schlüssel ist für jeden sichtbar: im TomTom-Portal auf die eigene Domain und die Routing API beschränken.
window.STROMSTOP = {tomtom: 'M5LFwy7jDDYtFK9S6gp1MSRlDLnY7aqK'};
// Zum Testen am eigenen Rechner: zweiten Schlüssel in config.lokal.js eintragen, die Datei bleibt aus Git heraus:
//   window.STROMSTOP = {tomtom: 'TESTSCHLÜSSEL'};
if (['localhost', '127.0.0.1'].includes(location.hostname)) document.write('<script src="config.lokal.js"><\/script>');
