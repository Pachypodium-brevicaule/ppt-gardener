"""Retain editable, non-recomputed totals and the full reporting window in PowerPoint."""
from package_io import ns,EMU,require

def split(shape,r,rect):
    node=shape['node']
    x,y,w,h=rect
    left=.546*w
    gap=.012*w
    require(left/(len(r['items'])+1)>=164 and h>=335,'Too small for the editable totals')
    table=node.find('.//a:tbl',ns)
    grid=table.find('a:tblGrid',ns)
    rows=table.findall('a:tr',ns)
    years=[g['columns'][0] for g in r['items']]
    totals=[g['columns'][-1] for g in r['items']]
    require(len(rows)==len(r['grid'])+2 and len(grid)==len(r['headings']),'Unexpected header rows')
    require(not table.xpath('.//a:fld|.//a:buAutoNum|.//a:blip',namespaces=ns),'Non-text table')
    for j,col in enumerate(list(grid)):
        if j==0 or j in totals:col.set('w',str(round(left*EMU/(len(totals)+1))))
        else:grid.remove(col)
    for k,row in enumerate(rows):
        cells=row.findall('a:tc',ns)
        require(len(cells)==len(r['headings']),'Unexpected cell count')
        row.set('h',str(round(h*EMU*(.14 if k==0 else .13 if k==1 else .73/(len(rows)-2)))))
        chosen=years if k==0 else totals
        for j,cell in enumerate(cells):
            if j and j not in chosen:
                row.remove(cell)
                continue
            if k==0 and j:
                require(''.join(cell.itertext()).strip()==r['items'][years.index(j)]['label'],'Year mismatch')
                cell.attrib.pop('gridSpan',None)
            if k==1 and j:
                group=r['items'][totals.index(j)]['columns']
                values=cell.findall('.//a:t',ns)
                require(values and ''.join(cell.itertext()).strip()==r['headings'][j],'Missing total')
                values[-1].text=(values[-1].text or '')+' ('+r['headings'][group[0]]+'–'+r['headings'][group[-2]]+')'
                for st in cell.xpath('.//a:rPr|.//a:endParaRPr',namespaces=ns):st.set('sz','1450')
            if k>1:
                require(''.join(cell.itertext()).strip()==r['grid'][k-2][j]['text'].strip(),'Total or row label mismatch')
                if j:
                    for p in cell.findall('./a:txBody/a:p/a:pPr',ns):p.set('algn','r')
                    cell.find('a:tcPr',ns).set('marR',str(14*EMU))
    r['native_columns']=[0]+totals
    return [x,y,left,h],[x+left+gap,y,w-left-gap,h]
