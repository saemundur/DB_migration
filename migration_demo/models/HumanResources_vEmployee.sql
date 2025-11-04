-- Auto-generated from MSSQL view [HumanResources].[vEmployee]

SELECT 
    e."\1"
    ,p."\1"
    ,p."\1"
    ,p."\1"
    ,p."\1"
    ,p."\1"
    ,e."\1"  
    ,pp."\1"
    ,pnt."\1" AS "\1"
    ,ea."\1"
    ,p."\1"
    ,a."\1"
    ,a."\1"
    ,a."\1"
    ,sp."\1" AS "\1" 
    ,a."\1"
    ,cr."\1" AS "\1" 
    ,p."\1"
FROM "\1"."\1" e
	INNER JOIN "\1"."\1" p
	ON p.e."\1" AS BusinessEntityID
    INNER JOIN "\1"."\1" bea 
    ON bea.e."\1" AS BusinessEntityID
    INNER JOIN "\1"."\1" a 
    ON a.bea."\1" AS AddressID
    INNER JOIN "\1"."\1" sp 
    ON sp.a."\1" AS StateProvinceID
    INNER JOIN "\1"."\1" cr 
    ON cr.sp."\1" AS CountryRegionCode
    LEFT OUTER JOIN "\1"."\1" pp
    ON pp.BusinessEntityID = p."\1"
    LEFT OUTER JOIN "\1"."\1" pnt
    ON pp.pnt."\1" AS PhoneNumberTypeID
    LEFT OUTER JOIN "\1"."\1" ea
    ON p.ea."\1"; AS BusinessEntityID