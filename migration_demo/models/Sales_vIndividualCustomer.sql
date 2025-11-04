-- Auto-generated from MSSQL view [Sales].[vIndividualCustomer]

SELECT 
    p."\1"
    ,p."\1"
    ,p."\1"
    ,p."\1"
    ,p."\1"
    ,p."\1"
    ,pp."\1"
	,pnt."\1" AS "\1"
    ,ea."\1"
    ,p."\1"
    ,at."\1" AS "\1"
    ,a."\1"
    ,a."\1"
    ,a."\1"
    ,sp."\1" AS StateProvinceName,a."\1"
    ,cr."\1" AS CountryRegionName,p."\1"
FROM "\1"."\1" p
    INNER JOIN "\1"."\1" bea 
    ON bea.p."\1" AS BusinessEntityID
    INNER JOIN "\1"."\1" a 
    ON a.bea."\1" AS AddressID
    INNER JOIN "\1"."\1" sp 
    ON sp.a."\1" AS StateProvinceID
    INNER JOIN "\1"."\1" cr 
    ON cr.sp."\1" AS CountryRegionCode
    INNER JOIN "\1"."\1" at 
    ON at.bea."\1" AS AddressTypeID
	INNER JOIN "\1"."\1" c
	ON c.p."\1" AS PersonID
	LEFT OUTER JOIN "\1"."\1" ea
	ON ea.p."\1" AS BusinessEntityID
	LEFT OUTER JOIN "\1"."\1" pp
	ON pp.p."\1" AS BusinessEntityID
	LEFT OUTER JOIN "\1"."\1" pnt
	ON pnt.pp."\1" AS PhoneNumberTypeID
WHERE c.StoreID IS NULL;