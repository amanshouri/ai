import fs from 'node:fs/promises';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const out = 'C:/Users/manshouri.a/Documents/ChatGPT/Farolin/outputs/01a17bf4-8102-7790-be22-3c221d50eb41';
await fs.mkdir(out, {recursive:true});
const kh = [
  ['999987','Bika KH — Forest Fruits'],
  ['999988','Farkhondeh KH — Apple Cinnamon'],
  ['999989','Farkhondeh KH — Cocoa Multi Cereals'],
  ['999990','Farkhondeh KH — Multi Cereals'],
  ['999991','Farkhondeh KH — Sugar Free'],
  ['999992','Farkhondeh KH — Dark Chocolate Sugar Free'],
  ['999993','Farkhondeh KH — Saffron Sugar Free'],
].map(([code,name])=>[code,name,'Box','Bx6 Box / Bx12 Box','Two options: 6 or 12 boxes. Confirm carton size.',null,null]);
const crackers = [
  ['999979','Fun Of Day Mini Cracker — BBQ'],
  ['999983','Fun Of Day Mini Cracker — Cheese'],
].map(([code,name])=>[code,name,'Units','Ux72 Box / Ux6 Box','Both packaging options have factor 72. Confirm carton size.',null,null]);
const missing = [
  ['9999118','Royal Joy Tart — Coco Chocolate','Units'],
  ['9999162','Meet Joy Dessert Cake — Black Mulberry','Pack'],
  ['9999163','Meet Joy Dessert Cake — Choco Velvet','Pack'],
  ['9999164','Meet Joy Dessert Cake — Chocolate','Pack'],
  ['9999165','Ben Croissant — Cocoa Cream','Units'],
].map(([code,name,unit])=>[code,name,unit,'Not configured','No packaging recorded. Confirm quantity and unit.',null,null]);
const rows = [...kh,...crackers,...missing];
if (rows.length!==14 || new Set(rows.map(r=>r[0])).size!==14) throw new Error('Incorrect SKU coverage');
const wb = Workbook.create();
const sheet = wb.worksheets.add('Carton Review');
sheet.showGridLines=false;
sheet.tabColor='#6B2C43';
sheet.getRange('A1:G20').format.font={name:'Arial',size:11,color:'#243746'};
sheet.getRange('A1:G20').format.verticalAlignment='center';
sheet.getRange('A2').values=[['Farolin Carton Quantity Review']];
sheet.getRange('A2').format.font={name:'Arial',size:16,bold:true,color:'#6B2C43'};
sheet.getRange('A2:G2').format.rowHeight=30;
sheet.getRange('A3').values=[['Source: Farolin ERP packaging review, 2026-11-25. Scope: 14 unresolved products in the sales-target list.']];
sheet.getRange('A3').format.font={name:'Arial',size:10,color:'#596875'};
sheet.getRange('A4').values=[['14 products: 9 with ambiguous packaging and 5 without packaging. Complete the two yellow columns using the current unit or specify the correct unit.']];
sheet.getRange('A4').format.font={name:'Arial',size:10,color:'#596875'};
sheet.getRange('A3:G4').format.rowHeight=22;
const headers=['Product Code','Product Name','Current Unit','Recorded Packaging','Reason to Confirm','Confirmed Qty per Carton','Confirmed Unit'];
sheet.getRange('A6:G6').values=[headers];
sheet.getRange('A7:G20').values=rows;
sheet.getRange('A7:A20').setNumberFormat('@');
sheet.getRange('F7:F20').setNumberFormat('#,##0');
const widths={A:95,B:340,C:80,D:190,E:330,F:150,G:120};
for (const [col,width] of Object.entries(widths)) sheet.getRange(`${col}1:${col}20`).format.columnWidthPx=width;
sheet.getRange('A6:G6').format={fill:'#6B2C43',font:{name:'Arial',size:11,bold:true,color:'#FFFFFF'},wrapText:true,horizontalAlignment:'center',verticalAlignment:'center',rowHeight:42};
sheet.getRange('A7:G20').format.rowHeight=48;
sheet.getRange('B7:B20').format.wrapText=true;
sheet.getRange('D7:E20').format.wrapText=true;
sheet.getRange('E7:E20').format.horizontalAlignment='left';
sheet.getRange('A7:D20').format.horizontalAlignment='left';
sheet.getRange('F7:G20').format.fill='#FFF2CC';
sheet.getRange('F7:F20').format.horizontalAlignment='right';
sheet.getRange('G7:G20').format.horizontalAlignment='center';
for(let r=7;r<=20;r++) if(r%2===0) sheet.getRange(`A${r}:E${r}`).format.fill='#F4F6F8';
const table=sheet.tables.add('A6:G20',true,'CartonReview');
table.style='TableStyleLight1';
sheet.freezePanes.freezeRows(6);
sheet.freezePanes.freezeColumns(1);
sheet.getRange('F7:F20').dataValidation={rule:{type:'whole',operator:'between',formula1:1,formula2:1000000}};
sheet.getRange('G7:G20').dataValidation={rule:{type:'list',values:['Box','Units','Pack']}};
wb.recalculate();
const values=sheet.getRange('A7:G20').values;
if(values.length!==14 || values.some((r,i)=>r[0]!==rows[i][0] || r[5]!==null || r[6]!==null)) throw new Error('Data verification failed');
console.log((await wb.inspect({kind:'table',range:'Carton Review!A6:G20',include:'values,formulas',tableMaxRows:3,tableMaxCols:7,maxChars:1800})).ndjson);
const preview=await wb.render({sheetName:'Carton Review',range:'A1:G20',scale:1,format:'png'});
await fs.writeFile(out+'/carton_review_preview.png',new Uint8Array(await preview.arrayBuffer()));
const xlsx=await SpreadsheetFile.exportXlsx(wb);
await xlsx.save(out+'/Farolin_Carton_Quantities_To_Confirm.xlsx');
console.log(JSON.stringify({file:out+'/Farolin_Carton_Quantities_To_Confirm.xlsx',products:rows.length,ambiguous:kh.length+crackers.length,missing:missing.length}));
