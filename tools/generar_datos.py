"""Genera data/Datos_Viscosidad_Mermeladas_UNAC2026.xlsx a partir de la Tabla S1 del artículo."""
import pandas as pd, sys
rows = [
# ID, Producto, T, Husillo, rpm, eta(mPa·s) or None, torque or None, indicacion, fuente
(1,'Piña',27,'R5',100,5263.2,None,'','Tabla'),(2,'Piña',27,'R5',100,5271.7,None,'','Tabla'),(3,'Piña',27,'R5',100,5254.7,None,'','Tabla'),
(4,'Piña',32,'R5',100,3390.9,None,'','Tabla'),(5,'Piña',32,'R5',100,3395.6,None,'','Tabla'),(6,'Piña',32,'R5',100,3407.9,None,'','Tabla'),
(7,'Piña',37,'R5',100,2728.6,None,'','Tabla'),(8,'Piña',37,'R5',100,2721.8,None,'','Tabla'),(9,'Piña',37,'R5',100,2725.4,None,'','Tabla'),
(10,'Piña',42,'R5',100,1893.0,None,'','Tabla'),(11,'Piña',42,'R5',100,1902.1,None,'','Tabla'),(12,'Piña',42,'R5',100,1894.7,None,'','Tabla'),
(13,'Piña',47,'R5',100,1424.9,None,'','Tabla'),(14,'Piña',47,'R5',100,1438.7,None,'','Tabla'),(15,'Piña',47,'R5',100,1436.6,None,'','Tabla'),
(16,'Piña',52,'R5',100,1101.8,None,'','Tabla'),(17,'Piña',52,'R5',100,1092.7,None,'','Tabla'),(18,'Piña',52,'R5',100,1103.3,None,'','Tabla'),
(19,'Naranja',29.4,'R6',100,7081.7,58.5,'','Tabla y fotografía'),(20,'Naranja',40.3,'R6',100,4927.5,40.7,'','Tabla y fotografía'),
(21,'Naranja',50.3,'R6',100,2238.5,18.5,'','Tabla y fotografía'),(22,'Naranja',60.9,'R6',100,2097.5,17.3,'','Tabla y fotografía'),
(23,'Naranja',70.5,'R6',100,1206.9,10.0,'','Tabla y fotografía'),
(24,'Mango',28,'R5',100,3832.0,79.1,'','Tabla y fotografía'),(25,'Mango',35,'R5',100,3449.4,71.2,'','Tabla y fotografía'),
(26,'Mango',40,'R5',100,2689.2,55.5,'','Tabla y fotografía'),(27,'Mango',45,'R5',100,2453.5,50.6,'','Tabla y fotografía'),
(28,'Mango',50,'R5',100,2262.0,None,'','Tabla'),
(29,'Fresa',70,'R3',100,772.1,63.7,'','Tabla'),(30,'Fresa',65,'R3',100,803.9,66.4,'','Tabla'),(31,'Fresa',65,'R3',50,1196.0,49.0,'','Tabla'),
(32,'Fresa',60,'R3',100,946.9,78.2,'','Tabla'),(33,'Fresa',55,'R3',100,1101.7,91.0,'','Tabla'),(34,'Fresa',55,'R3',50,1667.6,68.8,'','Tabla'),
(35,'Fresa',50,'R3',100,None,None,'E','Tabla'),(36,'Fresa',50,'R4',100,1639.5,67.5,'','Tabla'),(37,'Fresa',50,'R3',50,1885.9,77.9,'','Tabla'),
(38,'Piña',None,'R6',100,5381.7,44.4,'','Fotografía sin T'),(39,'Piña',None,'R5',100,3417.9,70.5,'','Fotografía sin T'),
(40,'Piña',None,'R6',100,3471.6,28.7,'','Fotografía sin T'),
]
cols=['ID','Producto','T (°C)','Husillo','rpm','Viscosidad (mPa·s)','Torque (%)','Indicación','Fuente']
df=pd.DataFrame(rows,columns=cols)
leeme=pd.DataFrame({'Columna':cols,'Descripción':[
 'Identificador de la lectura','Mermelada (producto comercial)','Temperatura de la muestra en °C (vacía si no se registró)',
 'Husillo del viscosímetro (R1–R7)','Velocidad de giro (rpm)','Viscosidad aparente indicada por el equipo (mPa·s); vacía si el equipo mostró «E»',
 'Torque (%) mostrado por el equipo; vacío si no se registró','«E» si el equipo indicó fuera de escala','Origen del registro']})
out=sys.argv[1]
with pd.ExcelWriter(out) as w:
    df.to_excel(w,'Lecturas',index=False); leeme.to_excel(w,'Leeme',index=False)
print('ok',len(df))
