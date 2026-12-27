"""Etiqueta independiente: tamaño físico explícito y QR original."""
from datetime import datetime
from document_canvas import Canvas,BLUE,GRAY
from corporate import settings
from reception import DEVICE_TYPES,ECUADOR_TZ

import label_sizes

SIZES={**label_sizes.SIZES,**label_sizes.LEGACY}

def dimensions(query):
    """Catálogo único de tamaños (label_sizes); 100 × 80 mm sigue disponible para preferencias guardadas."""
    return label_sizes.resolve(query.get('size',['100x60'])[0],query.get('width',[''])[0],query.get('height',[''])[0],'100x60',True)

def compact_label(order,width,height,show_client=False,monochrome=False):
    """Etiquetas pequeñas (menos de 80 × 50 mm): código de la orden, QR original y los datos del equipo que quepan completos."""
    scale=72/25.4;w=width*scale;h=height*scale;m=6;pdf=Canvas(w,h,'Etiqueta del equipo '+order['code'],monochrome);pdf.page()
    q=min(h-2*m-7,w*(.40 if width<50 else .46));tw=w-3*m-q;y=m
    size=9.0
    while size>5 and len(pdf.wrap(order['code'],tw,size))>1:size-=.5   # el código de la orden siempre en una línea
    for line in pdf.wrap(order['code'],tw,size)[:2]:pdf.text(line,m,y,size,True,BLUE);y+=size+2
    entries=[]
    if show_client:entries.append(('Cliente',order['client'],True))
    entries.extend([('',' · '.join(part for part in (DEVICE_TYPES.get(order['type'],order['type']),order.get('device_code') or '') if part),False),
                    ('',' '.join(str(order.get(k) or '') for k in ('brand','model')).strip(),False),('S/N',order.get('serial') or '',False)])
    for label,value,required in entries:
        if not value:continue
        lines=pdf.wrap((label+': ' if label else '')+value,tw,6)
        if y+7*len(lines)>h-m:
            if required:raise ValueError('Los datos no caben completos en esta etiqueta. Selecciona un tamaño mayor o desactiva el nombre del cliente.')
            continue
        for text in lines:pdf.text(text,m,y,6);y+=7
        y+=1
    pdf.qr(order['qr_url'],w-m-q,m,q);pdf.text('Seguimiento',w-m-q,m+q+1,5,False,GRAY)
    return pdf.finish()

def render_label(order,width=100,height=60,show_client=False,monochrome=False):
    if width<80 or height<50:return compact_label(order,width,height,show_client,monochrome)
    scale=72/25.4;w=width*scale;h=height*scale;m=8;company=settings();pdf=Canvas(w,h,'Etiqueta del equipo '+order['code'],monochrome);pdf.page();pdf.logo(m,7,34)
    pdf.text(company['name'],m+42,10,10,True,BLUE);pdf.text('ETIQUETA DEL EQUIPO',m+42,25,7,False,GRAY)
    pdf.text(order['code'],m,38,11,True,BLUE)
    received=datetime.fromisoformat(order['received_at']).astimezone(ECUADOR_TZ);pdf.text('Recepción: '+received.strftime('%d/%m/%Y %H:%M'),m,52,7,False,GRAY);pdf.line(m,64,w-2*m)
    qr_size=min(64,h-86);text_width=w-3*m-qr_size;y=70
    entries=[]
    if show_client:entries.append(('Cliente',order['client']))
    entries.extend([('Equipo',' · '.join(part for part in (order.get('device_code') or '',DEVICE_TYPES.get(order['type'],order['type'])) if part)),('Marca / modelo',' '.join(str(order.get(k) or '') for k in ('brand','model')) or 'No registrado'),('Serie',order.get('serial') or 'No registrada')])
    for label,value in entries:
        lines=pdf.wrap(label+': '+value,text_width,7)
        for text in lines:
            if y+9>h-m:raise ValueError('Los datos no caben completos en esta etiqueta. Selecciona un tamaño mayor o desactiva el nombre del cliente.')
            pdf.text(text,m,y,7);y+=9
        y+=3
    pdf.qr(order['qr_url'],w-m-qr_size,70,qr_size)
    pdf.text('Seguimiento',w-m-qr_size,70+qr_size+2,5.5,False,GRAY)
    return pdf.finish()
