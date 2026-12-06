import polars as pl
#import pandas as pd
import os
import csv

class datacenter():
    def __init__(self):
        '''
        data_path : base path for all the tables

        tables : dictionary with table names as keys, 
        and each of them is a dict with two keys, columns (a list of column names)
        and default (a list of tuples representing the rows of the table 
        by default, when the table is not found)


        main class to manage all the database schema
        
        There are two dimensions to manage:
        - the entity-relation model: which tables, columns and keys have to be stored
        - the data engine: csv file (polars or pandas), excel files (polars or pandas), 
        parquet files (polars), sqlite (sqlite), google spreadsheet (gsheets)


        data engine: 
        localhost polars saving everything in csv files, something in json file

        entity relation model:
        - invoices
        - orders
        - categories
        - products
        - ingredients

        advanced but useful:
        - session
        - discount
        - physical tables
        - payment methods

        json files:
        - receipt models (all in one file)

        '''

        self.data_path = "data\\csv"
        self.table_names = ['products', 'invoices', 'orders', 'categories', 'ingredients', 'recipes']
        self.table_paths = {name: f"{self.data_path}\\{name}.csv" for name in self.table_names}


        self.setup_db()

        ## create and save all tables in cache database
        self.database = {}
        for tab in self.table_names:
            self.database[tab] = pl.read_csv(self.table_paths[tab])

        ## create sql context
        self.ctx = pl.SQLContext(**self.database, eager=True)


    def setup_db(self):
        ## if the data directory is not found create it
        if not os.path.exists(self.data_path):
            print("Data path does not exist")
            os.makedirs(self.data_path)
        else:
            print("Data path exists, checking tables")

        deftables = self.default_tables()


        ## if a table is not found create the default version of it
        for p in self.table_paths.keys():
            if not os.path.exists(self.table_paths[p]):
                print(f"Table {p} does not exist, creating default version")
                newtab = pl.DataFrame(
                    deftables[p]["default"],
                    schema=deftables[p]["columns"],
                    orient="row",
                )

                newtab.write_csv(self.table_paths[p])


    def update_sql_context(self):
        self.ctx = pl.SQLContext(**self.database, eager=True)

    def save_table_as_csv(self, tabname):
        self.database[tabname].write_csv(self.table_paths[tabname])

    def refresh_table_from_csv(self, tabname):
        self.database[tabname] = pl.read_csv(self.table_paths[tabname])

    def append_row(self, tabname, new_row):
        self.append_row_to_table(tabname, new_row)
        self.append_row_to_csv(tabname, new_row)

    def append_row_to_csv(self, tabname, new_row):
        path = self.table_paths[tabname]
        with open(path, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(new_row)

    def append_row_to_table(self, tabname, new_row):
        '''
        tabname: nome di una tabella nello schema (products, invoices ..)
        new_row: list di k valori, con k numero di colonne della tabella, e di tipo corrispondente
        '''
        cols = self.database[tabname].columns
        if len(cols) != len(new_row):
            print('errore: diverso numero di elementi tra riga e dataframe')
        new_row = {cols[i] : new_row[i] for i in range(len(cols))}
        new_row = pl.DataFrame(new_row)
        self.database[tabname] = self.database[tabname].vstack(new_row)


    def remove_rows_by_filter(self, tabname, colname, colvalue):
        df = self.database[tabname]
        df_filtered = df.filter(pl.col(colname) != colvalue)
        self.database[tabname] = df_filtered
        self.save_table_as_csv(tabname)


    def update_row(self, tabname, colname, colvalue, new_row):

            condition = pl.col(colname) == colvalue
            cols = self.database[tabname].columns

            self.database[tabname] = self.database[tabname].with_columns(
                [
                    pl.when(condition)
                    .then(pl.lit(value))
                    .otherwise(pl.col(col))
                    .alias(col)
                    for col, value in zip(cols, new_row)
                ]
            )


##################### functions for the app pages

    def get_products_of_categories(self):

        cats = self.database['categories']['category'].to_list()
        catdict = {}
        for cat in cats:
            catdict[cat] = self.database["products"].filter(pl.col("category") == cat)['prod_name'].to_list()

        return catdict

    def get_colors_of_categories(self):
        return dict(zip(self.database["categories"]['category'].to_list(), self.database["categories"]['color'].to_list()))

    def get_prices_of_products(self):
        return dict(zip(self.database["products"]['prod_name'].to_list(), self.database["products"]['price'].to_list()))

    def get_invoice_ids(self):
        return self.database["invoices"]['invoice_id'].to_list()

    def next_invoice_id(self):
        newid = self.ctx.execute("select max(invoice_id)+1 as newid from invoices").item(0,0)
        newid = str(newid).rjust(3, '0')
        return newid

    def next_session_id(self):
        newid = self.ctx.execute("select max(session_id)+1 as newid from invoices").item(0,0)
        newid = str(newid).rjust(3, '0')
        return newid
    
    def get_invoice_by_id(self, invoice_id):
        print(f"Fetching invoice with ID: {invoice_id}")
        invoice = self.ctx.execute(f"select * from invoices where invoice_id = {invoice_id}").to_dicts()
        if len(invoice) == 0:
            print(f"No invoice found with ID: {invoice_id}")
            return None, None
        order = self.ctx.execute(f"select * from orders where invoice_id = {invoice_id}").to_dicts()
        return invoice, order


##################### default data

    def default_tables(self):
        return {
            'products': {
                'columns': ['prod_name', 'category', 'price', 'is_enabled', 'description'],
                'default': [
                    ('Margherita', 'Pizza', 7.50, True, 'Pizza classica con pomodoro e mozzarella'),
                    ('Diavola', 'Pizza', 9.00, True, 'Pizza con salame piccante'),
                    ('Coca Cola 33cl', 'Bibita', 2.50, True, 'Bibita gassata'),
                    ('Tiramisu', 'Dolce', 5.00, True, 'Dolce al mascarpone e caffè'),
                    ('Pizza del Mese', 'Pizza', 11.50, False, 'Prodotto temporaneamente non disponibile'),
                ]
            },

            'categories': {
                'columns': ['category', 'color'],
                'default': [
                    ('Pizza', '#E74C3C'),
                    ('Bibita', '#3498DB'),
                    ('Dolce', '#F1C40F'),
                ]
            },

            'ingredients': {
                'columns': ['ing_name', 'unit_price', 'unit_measure', 'unit_kcal'],
                'default': [
                    ('Impasto', 0.01, 'g', 2.7),
                    ('Pomodoro', 0.006, 'g', 0.18),
                    ('Mozzarella', 0.015, 'g', 2.8),
                    ('Salame Piccante', 0.025, 'g', 4.5),
                    ('Mascarpone', 0.020, 'g', 4.3),
                    ('Caffe', 0.050, 'ml', 0.02),
                ]
            },

            'recipes': {
                'columns': ['prod_name', 'ing_name', 'qty'],
                'default': [
                    ('Margherita', 'Impasto', 250),
                    ('Margherita', 'Pomodoro', 80),
                    ('Margherita', 'Mozzarella', 100),

                    ('Diavola', 'Impasto', 250),
                    ('Diavola', 'Pomodoro', 80),
                    ('Diavola', 'Mozzarella', 100),
                    ('Diavola', 'Salame Piccante', 60),

                    ('Tiramisu', 'Mascarpone', 120),
                    ('Tiramisu', 'Caffe', 30),
                ]
            },

            'orders': {
                'columns': ['invoice_id', 'prod_name', 'qty'],
                'default': [
                    ('001', 'Margherita', 2),
                    ('001', 'Coca Cola 33cl', 2),
                    ('002', 'Diavola', 1),
                    ('002', 'Tiramisu', 1),
                    ('003', 'Margherita', 1),
                ]
            },

            'invoices': {
                'columns': ['session_id', 'invoice_id', 'customer_name', 'base_price', 'tot_discounts', 'final_price', 'date', 'time', 'payment_method', 'delivery_service', 'table_id', 'notes'],
                'default': [
                    ('001', '001', 'Mario Rossi', 20.00, 0.00, 20.00, '2026-08-20', '12:15:00.123456', 'Cash', 'Tray', '01', ''),
                    ('001', '002', 'Giulia Bianchi', 14.00, 2.00, 12.00, '2026-08-20', '13:45:00.654321', 'Credit Card', 'Tray', '04', 'Coupon ESTATE'),
                    ('001', '003', 'Luca Verdi', 7.50, 0.00, 7.50, '2026-08-21', '19:10:00.987654', 'PayPal', 'Takeaway', '02', ''),
                ]
            }
        }   
