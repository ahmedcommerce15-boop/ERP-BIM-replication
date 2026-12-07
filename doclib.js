// doclib.js - shared docx helpers
const D = require('docx');
const { Paragraph, TextRun, Table, TableRow, TableCell, WidthType, AlignmentType, ShadingType, HeadingLevel, BorderStyle } = D;
const F = 'Times New Roman';
const W = 9360; // 6.5in text width
function runs(x, base = {}) {
  if (typeof x === 'string') return [new TextRun({ text: x, font: F, size: 24, ...base })];
  return x.map(r => typeof r === 'string' ? new TextRun({ text: r, font: F, size: 24, ...base }) : new TextRun({ font: F, size: 24, ...base, ...r }));
}
const P = (x, o = {}) => new Paragraph({ spacing: { after: 160, line: 360 }, alignment: o.align || AlignmentType.JUSTIFIED, ...o.p, children: runs(x, o.r) });
const H1 = t => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: F })] });
const H2 = t => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: F })] });
const H3 = t => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: F })] });
const CAP = t => new Paragraph({ keepNext: true, spacing: { before: 200, after: 80 }, children: [new TextRun({ text: t, font: F, size: 22, bold: true })] });
const NOTE = t => new Paragraph({ spacing: { before: 60, after: 200 }, children: [new TextRun({ text: t, font: F, size: 18, italics: true })] });
const EQ = (t, n) => new Paragraph({ spacing: { before: 120, after: 120 }, alignment: AlignmentType.CENTER, children: [new TextRun({ text: t, font: 'Cambria Math', size: 24 }), new TextRun({ text: n ? `\t(${n})` : '', font: F, size: 24 })], tabStops: [{ type: D.TabStopType.RIGHT, position: W }] });
const BUL = (x, ref = 'bul') => new Paragraph({ numbering: { reference: ref, level: 0 }, spacing: { after: 80, line: 320 }, children: runs(x) });
function TBL(widths, head, rows, fs = 18) {
  const tot = widths.reduce((a, b) => a + b, 0);
  const cell = (t, w, h) => new TableCell({
    width: { size: w, type: WidthType.DXA }, margins: { top: 40, bottom: 40, left: 80, right: 80 },
    shading: h ? { type: ShadingType.CLEAR, color: 'auto', fill: 'E7E6E6' } : undefined,
    children: String(t).split('\n').map(line => new Paragraph({ children: [new TextRun({ text: line, font: F, size: fs, bold: !!h })] }))
  });
  return new Table({
    width: { size: tot, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, cantSplit: true, children: head.map((t, i) => cell(t, widths[i], true)) }),
    ...rows.map(r => new TableRow({ cantSplit: true, children: r.map((t, i) => cell(t, widths[i], false)) }))]
  });
}
function doc(children) {
  return new D.Document({
    styles: {
      default: { document: { run: { font: F, size: 24 } } },
      paragraphStyles: [
        { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: F, size: 28, bold: true }, paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, outlineLevel: 0 } },
        { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: F, size: 25, bold: true }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
        { id: 'Heading3', name: 'Heading 3', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: F, size: 24, bold: true, italics: true }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 2 } },
      ]
    },
    numbering: { config: [{ reference: 'bul', levels: [{ level: 0, format: D.LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] }] },
    sections: [{
      properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1273, right: 1273 } } },
      footers: { default: new D.Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [D.PageNumber.CURRENT], font: F, size: 20 })] })] }) },
      children
    }]
  });
}
module.exports = { D, P, H1, H2, H3, CAP, NOTE, EQ, BUL, TBL, doc, runs, F, W };
